# SPDX-License-Identifier: GPL-3.0-only
"""Build for the NBT (QNX 6.5.0, x86) with Zig's clang and lld on Windows, against a local QNX 6.5 SDK.

MMSA TECH's replacement for myNBT's qcc setup. The SDK (headers, libc, crt files) is not in the repository:
NBT_QNX_SDK names it, else <nbt-tool>/nbt-toolchain-main/nbt-toolchain-main/sdk. Zig: pip install ziglang==0.15.2,
or NBT_ZIG = zig.exe. Code generation follows QNX 6.5's own compiler: i386 SysV ABI, 4-byte stack (realigned),
constructors in .ctors run by gcc's crtbegin, emulated TLS, no stack protector.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys

REPOSITORY = Path(__file__).resolve().parents[2]
NBT_TOOL = REPOSITORY.parents[1]
HMI_LIBS_DIR = NBT_TOOL / "app/xdrive_src/hmi-libs"
DSI_LIB = NBT_TOOL / "app/xdrive_src/libsys_dsi_base.so.2"
GCC_SUBDIR = "x86/usr/lib/gcc/i486-pc-nto-qnx6.5.0/4.4.2"

COMMON = ["-target", "x86-linux-none", "-mcpu=pentium4", "-mstackrealign", "-O2", "-Wall",
          "-fno-stack-protector", "-femulated-tls", "-fno-use-init-array", "-fno-asynchronous-unwind-tables",
          "-fno-unwind-tables", "-nostdinc", "-U__linux__", "-U__linux", "-Ulinux", "-U__gnu_linux__",
          "-D__QNX__", "-D__QNXNTO__", "-D__unix__", "-D__unix", "-D__ELF__", "-D__X86__", "-D__LITTLEENDIAN__",
          "-D_QNX_SOURCE"]
CXX_ONLY = ["-std=gnu++11", "-nostdinc++", "-fno-exceptions", "-fno-rtti", "-fno-threadsafe-statics",
            "-fno-use-cxa-atexit", "-Wno-c++11-narrowing"]
C_ONLY = ["-std=gnu99"]
LINK = ["-Wl,--hash-style=sysv", "-Wl,--disable-new-dtags", "-Wl,-z,norelro",
        "-Wl,--build-id=none", "-Wl,-s"]


def sdp_root():
    if os.environ.get("NBT_QNX_SDK"):
        return Path(os.environ["NBT_QNX_SDK"])
    return NBT_TOOL / "nbt-toolchain-main/nbt-toolchain-main/sdk"


def zig():
    if os.environ.get("NBT_ZIG"):
        return [os.environ["NBT_ZIG"]]
    return [sys.executable, "-m", "ziglang"]


def use_toolchain():
    sdk = sdp_root()
    if not (sdk / "qnx6/usr/include/stdio.h").is_file():
        raise SystemExit("QNX 6.5 SDK not found at %s (set NBT_QNX_SDK)" % sdk)
    print("toolchain zig + QNX SDK %s" % sdk, flush=True)


def _includes():
    sdk = sdp_root() / "qnx6/usr/include"
    zig_lib = subprocess.check_output(zig() + ["env"], text=True)
    lib = next(line.split("=", 1)[1].strip().strip('",') for line in zig_lib.splitlines() if ".lib_dir" in line)
    lib = lib.replace("\\\\", "\\")
    return ["-isystem", str(Path(lib) / "include"), "-isystem", str(sdk / "c++/4.4.2"),
            "-isystem", str(sdk / "c++/4.4.2/i486-pc-nto-qnx6.5.0"), "-isystem", str(sdk), "-I", str(REPOSITORY)]


def _compile(sources, out_dir, extra=()):
    objects = []
    for index, source in enumerate(sources):
        source = Path(source)
        cxx = source.suffix in (".cpp", ".cc")
        obj = Path(out_dir) / ("%02d_%s.o" % (index, source.stem))
        command = zig() + (["c++"] if cxx else ["cc"]) + COMMON + (CXX_ONLY if cxx else C_ONLY)
        subprocess.run(command + _includes() + list(extra) + ["-c", str(source), "-o", str(obj)], check=True)
        objects.append(obj)
    return objects


def _no_constructors(binary):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from elf_sections import section_names
    found = {".init_array", ".ctors"} & set(section_names(Path(binary).read_bytes()))
    if found:
        raise SystemExit("%s has %s: a page library must not need constructors" % (binary, ", ".join(sorted(found))))


def compile_shared(target, sources, libraries, defines=()):
    """an iDrive page library: no crt files, every import resolved by the libraries given"""
    target = Path(target)
    work = target.parent / (target.name + ".obj")
    work.mkdir(parents=True, exist_ok=True)
    objects = _compile(sources, work, ["-fPIC", "-fvisibility=hidden", *defines])
    command = zig() + ["c++", "-target", "x86-linux-none", "-shared", "-nostdlib", "-fPIC", *LINK, "-Wl,-z,defs",
                       "-Wl,-soname," + target.name, *map(str, objects), *map(str, libraries), "-o", str(target)]
    subprocess.run(command, check=True)
    shutil.rmtree(work, ignore_errors=True)
    _no_constructors(target)


def compile_program(target, sources, libraries=(), defines=()):
    """a QNX program: crt1/crti/crtbegin from the SDK, libc.so.3 at run time, the static libc after it"""
    target = Path(target)
    sdk = sdp_root()
    lib, gcc = sdk / "qnx6/x86/lib", sdk / GCC_SUBDIR
    work = target.parent / (target.name + ".obj")
    work.mkdir(parents=True, exist_ok=True)
    objects = _compile(sources, work, ["-fno-pic", *defines])
    command = zig() + ["ld.lld", "-m", "elf_i386", "--hash-style=sysv", "--disable-new-dtags", "-z", "norelro",
                       "-z", "nognustack", "--no-rosegment", "--build-id=none", "-s", "--exclude-libs", "libgcc.a",
                       "--dynamic-linker=/usr/lib/ldqnx.so.2", "--image-base=0x08048000", "-L", str(lib),
                       "-rpath-link", str(lib), "--as-needed", str(lib / "crt1.o"), str(lib / "crti.o"), str(gcc / "crtbegin.o"),
                       *map(str, objects), *map(str, libraries), str(gcc / "libgcc.a"), str(lib / "libc.so.3"),
                       str(lib / "libc.a"), str(gcc / "libgcc.a"), str(gcc / "crtend.o"), str(lib / "crtn.o"),
                       "-o", str(target)]
    subprocess.run(command, check=True)
    shutil.rmtree(work, ignore_errors=True)
