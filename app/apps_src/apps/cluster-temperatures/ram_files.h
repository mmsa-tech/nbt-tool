// SPDX-License-Identifier: GPL-3.0-only
// this app's files in the head unit's memory
#ifndef APPS_CLUSTER_TEMPERATURES_RAM_FILES_H
#define APPS_CLUSTER_TEMPERATURES_RAM_FILES_H
#define RAM3_CLUSTER_VALUES "/fs/ram3/cluster-temps.values"   /* page -> nbt_dials, once a second */
#define RAM3_CLUSTER_STATE "/fs/ram3/cluster-temps.state"     /* nbt_dials -> page */
#define RAM3_CLUSTER_LOCK "/fs/ram3/cluster-temps.lock"
#define RAM3_CLUSTER_PAGE_LOG "/fs/ram3/cluster-temps-page.log"
#define RAM3_CLUSTER_READER_LOG "/fs/ram3/cluster-temps-dials.log"
/* the phone's route guidance, as nbt-aacp writes it */
#define RAM3_PHONE_ROUTE "/fs/ram3/nbt-aa-native/nav.state"
#endif
