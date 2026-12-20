// SPDX-License-Identifier: GPL-3.0-only
// texts, parcels and list models in the page fixture: the rows each list got, and the row a press reports
#ifndef APPS_FAULT_CODES_PAGE_TEST_PAGE_TABLE_HPP
#define APPS_FAULT_CODES_PAGE_TEST_PAGE_TABLE_HPP

#include "platform/idrive/idrive_framework.hpp"
#include <assert.h>
#include <map>
#include <stdlib.h>
#include <string.h>
#include <string>
#include <vector>

namespace bmw {
// a text keeps its own copy, as the framework's does; a CDS reply is read while the caller's buffer lives
template<> BasicString<char>::BasicString(const char* text) : characters_(strdup(text)) {}
template<> BasicString<char>::~BasicString() { free(characters_); }
template<> BasicString<unsigned short>::BasicString(const unsigned short* text)
    : characters_(const_cast<unsigned short*>(text)) {}
template<> BasicString<unsigned short>::~BasicString() {}
}

// after the texts above, which its cells use
#include "platform/idrive/data_table.hpp"

namespace bmw {
static std::map<unsigned, std::vector<std::string> > lists;
static std::map<const DataTableBase*, std::map<unsigned, Variant> > cells;
static int pressed_row;
// runs once inside the next model call, as a focus change iDrive delivers while the call is under way
static void (*inside_model)();
static void duringModel() {
    void (*hook)() = inside_model;
    inside_model = 0;
    if (hook) hook();
}

Parcel::Parcel(bool value) : storage_() { storage_[0] = value; }
bool Parcel::readBool(bool& value) const { value = storage_[0] != 0; return true; }
bool Parcel::readInt32(int& value) const { value = pressed_row; return true; }

DataTableBase::DataTableBase(Map<unsigned, Variant>* columns, unsigned count) : columns_(columns), count_(count) {}
Variant& DataTableBase::at(unsigned row, unsigned column) const {
    assert(column < count_ && column == 0);
    std::map<unsigned, Variant>& rows = cells[this];
    if (!rows.count(row)) rows[row].impl = 0;
    return rows[row];
}
void DataTableBase::clear() {
    std::map<unsigned, Variant>& rows = cells[this];
    for (std::map<unsigned, Variant>::iterator i = rows.begin(); i != rows.end(); ++i) delete i->second.impl;
    cells.erase(this);
}
// the text a cell holds: TextCell keeps one BasicString, whose first word points at the characters
static std::string cellText(const Variant& cell) {
    assert(cell.impl && cell.impl->type() == 34);
    Variant::IObjectContainer* copy = cell.impl->clone();
    const BasicString<char>& value = *reinterpret_cast<const BasicString<char>*>(
        reinterpret_cast<const char*>(copy) + sizeof(void*));
    const std::string result(value.data());
    delete copy;
    return result;
}

bool PluginApp::updateModel(unsigned model, const DataTableBase& table) {
    duringModel();
    std::vector<std::string>& rows = lists[model];
    rows.clear();
    std::map<unsigned, Variant>& stored = cells[&table];
    for (unsigned row = 0; row < stored.size(); ++row) {
        assert(stored.count(row));
        rows.push_back(cellText(stored[row]));
    }
    return true;
}
}
#endif
