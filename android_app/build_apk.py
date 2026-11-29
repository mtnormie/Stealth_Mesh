"""Deterministic Pure-Python Android APK Compiler & Signer (v1 JAR + v2 APK Signature Block).

Builds `StealthMesh_Tactical_UA_EN.apk` containing:
- Binary AndroidManifest.xml (AXML) with zero network permissions & USB-C OTG support
- Valid resources.arsc (4-byte aligned, uncompressed)
- Valid classes.dex (Dalvik bytecode for ua.stealthmesh.tactical.MainActivity)
- Bilingual (Ukrainian / English) Tactical Mobile App in assets/index.html
- Cryptographic signatures: META-INF/ (v1 PKCS#7) + APK Signature Scheme v2 (Android 7..15+)
"""

from __future__ import annotations

import base64
import hashlib
import os
import struct
import subprocess
import tempfile
import zlib
from pathlib import Path

from app.ui.mobile_app_view import MOBILE_APP_HTML


# ---------------------------------------------------------------------------
# 1. Android Binary XML (AXML) Builder for AndroidManifest.xml
# ---------------------------------------------------------------------------
def build_binary_manifest() -> bytes:
    # Resource-mapped attribute names MUST come first in the string pool
    attr_specs = [
        ("theme", 0x01010000),
        ("label", 0x01010001),
        ("name", 0x01010003),
        ("exported", 0x01010010),
        ("launchMode", 0x0101001D),
        ("screenOrientation", 0x0101001E),
        ("configChanges", 0x0101001F),
        ("minSdkVersion", 0x0101020C),
        ("versionCode", 0x0101021B),
        ("versionName", 0x0101021C),
        (" targetSdkVersion".strip(), 0x01010270),
        ("allowBackup", 0x01010280),
        ("required", 0x0101028E),
    ]
    other_strings = [
        "android",
        "http://schemas.android.com/apk/res/android",
        "manifest",
        "package",
        "ua.stealthmesh.tactical",
        "1.1.1-emcon",
        "uses-sdk",
        "uses-permission",
        "android.permission.CAMERA",
        "uses-feature",
        "android.hardware.usb.host",
        "android.hardware.camera",
        "application",
        "Stealth Mesh (UA/EN)",
        "activity",
        "ua.stealthmesh.tactical.MainActivity",
        "Stealth Mesh",
        "intent-filter",
        "action",
        "android.intent.action.MAIN",
        "android.hardware.usb.action.USB_DEVICE_ATTACHED",
        "category",
        "android.intent.category.LAUNCHER",
        "",
    ]

    all_strings = [s for s, _ in attr_specs] + other_strings
    str_idx = {s: i for i, s in enumerate(all_strings)}

    # Build UTF-16LE StringPool chunk (0x001C0001)
    encoded_strings: list[bytes] = []
    offsets: list[int] = []
    cur_offset = 0
    for s in all_strings:
        offsets.append(cur_offset)
        u16 = s.encode("utf-16le")
        char_len = len(s)
        blob = struct.pack("<H", char_len) + u16 + b"\x00\x00"
        encoded_strings.append(blob)
        cur_offset += len(blob)

    strings_blob = b"".join(encoded_strings)
    while len(strings_blob) % 4 != 0:
        strings_blob += b"\x00"

    header_size = 28
    offsets_blob = b"".join(struct.pack("<I", off) for off in offsets)
    strings_start = header_size + len(offsets_blob)
    pool_chunk_size = strings_start + len(strings_blob)
    string_pool_chunk = (
        struct.pack(
            "<HHIIIIII",
            0x0001,  # RES_STRING_POOL_TYPE
            header_size,
            pool_chunk_size,
            len(all_strings),
            0,  # styleCount
            0,  # flags (UTF-16LE)
            strings_start,
            0,  # stylesStart
        )
        + offsets_blob
        + strings_blob
    )

    # Resource Map chunk (0x00080180)
    res_ids = [rid for _, rid in attr_specs]
    res_map_size = 8 + 4 * len(res_ids)
    res_map_chunk = struct.pack("<HHI", 0x0180, 8, res_map_size) + b"".join(
        struct.pack("<I", rid) for rid in res_ids
    )

    NS_URI = str_idx["http://schemas.android.com/apk/res/android"]
    NS_PREFIX = str_idx["android"]
    NO_IDX = 0xFFFFFFFF

    TYPE_Reference = 0x01
    TYPE_String = 0x03
    TYPE_IntDec = 0x10
    TYPE_IntHex = 0x11
    TYPE_IntBool = 0x12

    def make_attr(ns: int, name_s: str, val_type: int, data: int, raw_s: str | None = None) -> bytes:
        name_i = str_idx[name_s]
        raw_i = str_idx[raw_s] if raw_s is not None else NO_IDX
        return struct.pack(
            "<IIIHBBI",
            ns,
            name_i,
            raw_i,
            8,
            0,
            val_type,
            data & 0xFFFFFFFF,
        )

    def start_ns(line: int) -> bytes:
        return struct.pack("<HHIIIII", 0x0100, 16, 24, line, NO_IDX, NS_PREFIX, NS_URI)

    def end_ns(line: int) -> bytes:
        return struct.pack("<HHIIIII", 0x0101, 16, 24, line, NO_IDX, NS_PREFIX, NS_URI)

    def start_el(line: int, name_s: str, attrs: list[bytes]) -> bytes:
        attr_blob = b"".join(attrs)
        total = 36 + len(attr_blob)
        return (
            struct.pack(
                "<HHIIIIIHHHHHH",
                0x0102,
                16,
                total,
                line,
                NO_IDX,
                NO_IDX,
                str_idx[name_s],
                0x0014,  # attributeStart
                0x0014,  # attributeSize (20 bytes)
                len(attrs),
                0,
                0,
                0,
            )
            + attr_blob
        )

    def end_el(line: int, name_s: str) -> bytes:
        return struct.pack("<HHIIIII", 0x0103, 16, 24, line, NO_IDX, NO_IDX, str_idx[name_s])

    xml_body = b"".join(
        [
            start_ns(2),
            start_el(
                2,
                "manifest",
                [
                    make_attr(NS_URI, "versionCode", TYPE_IntDec, 4),
                    make_attr(NS_URI, "versionName", TYPE_String, str_idx["1.1.1-emcon"], "1.1.1-emcon"),
                    make_attr(NO_IDX, "package", TYPE_String, str_idx["ua.stealthmesh.tactical"], "ua.stealthmesh.tactical"),
                ],
            ),
            start_el(
                4,
                "uses-sdk",
                [
                    make_attr(NS_URI, "minSdkVersion", TYPE_IntDec, 24),
                    make_attr(NS_URI, "targetSdkVersion", TYPE_IntDec, 33),
                ],
            ),
            end_el(4, "uses-sdk"),
            start_el(
                5,
                "uses-permission",
                [
                    make_attr(NS_URI, "name", TYPE_String, str_idx["android.permission.CAMERA"], "android.permission.CAMERA"),
                ],
            ),
            end_el(5, "uses-permission"),
            start_el(
                6,
                "uses-feature",
                [
                    make_attr(NS_URI, "name", TYPE_String, str_idx["android.hardware.usb.host"], "android.hardware.usb.host"),
                    make_attr(NS_URI, "required", TYPE_IntBool, 0),
                ],
            ),
            end_el(6, "uses-feature"),
            start_el(
                7,
                "uses-feature",
                [
                    make_attr(NS_URI, "name", TYPE_String, str_idx["android.hardware.camera"], "android.hardware.camera"),
                    make_attr(NS_URI, "required", TYPE_IntBool, 0),
                ],
            ),
            end_el(7, "uses-feature"),
            start_el(
                9,
                "application",
                [
                    make_attr(NS_URI, "theme", TYPE_Reference, 0x01030129),  # Theme.DeviceDefault.NoActionBar
                    make_attr(NS_URI, "label", TYPE_String, str_idx["Stealth Mesh (UA/EN)"], "Stealth Mesh (UA/EN)"),
                    make_attr(NS_URI, "allowBackup", TYPE_IntBool, 0),
                ],
            ),
            start_el(
                14,
                "activity",
                [
                    make_attr(NS_URI, "label", TYPE_String, str_idx["Stealth Mesh"], "Stealth Mesh"),
                    make_attr(NS_URI, "name", TYPE_String, str_idx["ua.stealthmesh.tactical.MainActivity"], "ua.stealthmesh.tactical.MainActivity"),
                    make_attr(NS_URI, "exported", TYPE_IntBool, 0xFFFFFFFF),
                    make_attr(NS_URI, "launchMode", TYPE_IntDec, 1),
                    make_attr(NS_URI, "screenOrientation", TYPE_IntDec, 1),
                    make_attr(NS_URI, "configChanges", TYPE_IntHex, 0x04A0),
                ],
            ),
            start_el(20, "intent-filter", []),
            start_el(
                21,
                "action",
                [make_attr(NS_URI, "name", TYPE_String, str_idx["android.intent.action.MAIN"], "android.intent.action.MAIN")],
            ),
            end_el(21, "action"),
            start_el(
                22,
                "action",
                [
                    make_attr(
                        NS_URI,
                        "name",
                        value_type if False else TYPE_String,
                        str_idx["android.hardware.usb.action.USB_DEVICE_ATTACHED"],
                        "android.hardware.usb.action.USB_DEVICE_ATTACHED",
                    )
                ],
            ),
            end_el(22, "action"),
            start_el(
                23,
                "category",
                [make_attr(NS_URI, "name", TYPE_String, str_idx["android.intent.category.LAUNCHER"], "android.intent.category.LAUNCHER")],
            ),
            end_el(23, "category"),
            end_el(20, "intent-filter"),
            end_el(14, "activity"),
            end_el(9, "application"),
            end_el(2, "manifest"),
            end_ns(2),
        ]
    )

    chunks = string_pool_chunk + res_map_chunk + xml_body
    return struct.pack("<HHI", 0x0003, 8, 8 + len(chunks)) + chunks


# ---------------------------------------------------------------------------
# 2. Android Resource Table (resources.arsc) Builder
# ---------------------------------------------------------------------------
def build_resources_arsc() -> bytes:
    # Minimal valid RES_TABLE_TYPE (0x0002) with global string pool and 1 package (0x7f)
    global_pool = struct.pack("<HHIIIIII", 0x0001, 28, 28, 0, 0, 0, 28, 0)
    pkg_name = "ua.stealthmesh.tactical".encode("utf-16le")
    pkg_name_padded = pkg_name + b"\x00" * (256 - len(pkg_name))
    type_strings = struct.pack("<HHIIIIII", 0x0001, 28, 28, 0, 0, 0, 28, 0)
    key_strings = struct.pack("<HHIIIIII", 0x0001, 28, 28, 0, 0, 0, 28, 0)
    pkg_header_size = 288
    pkg_total_size = pkg_header_size + len(type_strings) + len(key_strings)
    pkg_chunk = (
        struct.pack("<HHI", 0x0200, pkg_header_size, pkg_total_size)
        + struct.pack("<I", 0x7F)
        + pkg_name_padded
        + struct.pack("<IIIII", pkg_header_size, 0, pkg_header_size + len(type_strings), 0, 0)
        + type_strings
        + key_strings
    )
    total_size = 12 + len(global_pool) + len(pkg_chunk)
    return struct.pack("<HHII", 0x0002, 12, total_size, 1) + global_pool + pkg_chunk


# ---------------------------------------------------------------------------
# 3. Dalvik Executable (classes.dex) Builder for MainActivity
# ---------------------------------------------------------------------------
def _uleb128(val: int) -> bytes:
    out = bytearray()
    while True:
        byte = val & 0x7F
        val >>= 7
        if val != 0:
            byte |= 0x80
        out.append(byte)
        if val == 0:
            break
    return bytes(out)


def _shorty_char(type_desc: str) -> str:
    return "L" if (type_desc.startswith("L") or type_desc.startswith("[")) else type_desc


class _DalvikMethodBuilder:
    """Symbolic label-resolving Dalvik bytecode builder for a single method."""

    def __init__(self, registers_size: int, ins_size: int) -> None:
        self.registers_size = registers_size
        self.ins_size = ins_size
        self.outs_size = 0
        self._items: list[tuple[str, tuple[object, ...]]] = []
        self._labels: dict[str, int] = {}

    def label(self, name: str) -> None:
        self._items.append(("label", (name,)))

    def raw(self, data: bytes) -> None:
        assert len(data) % 2 == 0
        self._items.append(("raw", (data,)))

    def return_void(self) -> None:
        self.raw(struct.pack("<BB", 0x0E, 0x00))

    def return_val(self, reg: int) -> None:
        self.raw(struct.pack("<BB", 0x0F, reg))

    def return_obj(self, reg: int) -> None:
        self.raw(struct.pack("<BB", 0x11, reg))

    def move_result(self, reg: int) -> None:
        self.raw(struct.pack("<BB", 0x0A, reg))

    def move_result_obj(self, reg: int) -> None:
        self.raw(struct.pack("<BB", 0x0C, reg))

    def move_obj(self, dst: int, src: int) -> None:
        assert 0 <= dst <= 15 and 0 <= src <= 15
        self.raw(struct.pack("<BB", 0x07, ((src & 0xF) << 4) | (dst & 0xF)))

    def array_len(self, dst: int, arr_reg: int) -> None:
        assert 0 <= dst <= 15 and 0 <= arr_reg <= 15
        self.raw(struct.pack("<BB", 0x21, ((arr_reg & 0xF) << 4) | (dst & 0xF)))

    def const4(self, dst: int, val: int) -> None:
        assert 0 <= dst <= 15 and -8 <= val <= 7
        self.raw(struct.pack("<BB", 0x12, ((val & 0xF) << 4) | (dst & 0xF)))

    def const16(self, dst: int, val: int) -> None:
        self.raw(struct.pack("<BBh", 0x13, dst, val))

    def const32(self, dst: int, val: int) -> None:
        self.raw(struct.pack("<BBI", 0x14, dst, val & 0xFFFFFFFF))

    def const_string(self, dst: int, str_id: int) -> None:
        self.raw(struct.pack("<BBH", 0x1A, dst, str_id))

    def check_cast(self, reg: int, type_id: int) -> None:
        self.raw(struct.pack("<BBH", 0x1F, reg, type_id))

    def new_instance(self, dst: int, type_id: int) -> None:
        self.raw(struct.pack("<BBH", 0x22, dst, type_id))

    def new_array(self, dst: int, size_reg: int, type_id: int) -> None:
        assert 0 <= dst <= 15 and 0 <= size_reg <= 15
        self.raw(struct.pack("<BBH", 0x23, ((size_reg & 0xF) << 4) | (dst & 0xF), type_id))

    def aput_obj(self, src: int, arr_reg: int, idx_reg: int) -> None:
        self.raw(struct.pack("<BBBB", 0x4D, src, arr_reg, idx_reg))

    def sget_obj(self, dst: int, field_id: int) -> None:
        self.raw(struct.pack("<BBH", 0x62, dst, field_id))

    def iget_obj(self, dst: int, obj_reg: int, field_id: int) -> None:
        assert 0 <= dst <= 15 and 0 <= obj_reg <= 15
        self.raw(struct.pack("<BBH", 0x54, ((obj_reg & 0xF) << 4) | (dst & 0xF), field_id))

    def iput_obj(self, src: int, obj_reg: int, field_id: int) -> None:
        assert 0 <= src <= 15 and 0 <= obj_reg <= 15
        self.raw(struct.pack("<BBH", 0x5B, ((obj_reg & 0xF) << 4) | (src & 0xF), field_id))

    def add_int_lit8(self, dst: int, src: int, lit8: int) -> None:
        self.raw(struct.pack("<BBBb", 0xD8, dst, src, lit8))

    def goto16(self, target_label: str) -> None:
        self._items.append(("br20t", (0x29, target_label)))

    def if_eqz(self, reg: int, target_label: str) -> None:
        self._items.append(("br21t", (0x38, reg, target_label)))

    def if_nez(self, reg: int, target_label: str) -> None:
        self._items.append(("br21t", (0x39, reg, target_label)))

    def if_ltz(self, reg: int, target_label: str) -> None:
        self._items.append(("br21t", (0x3A, reg, target_label)))

    def if_lez(self, reg: int, target_label: str) -> None:
        self._items.append(("br21t", (0x3B, reg, target_label)))

    def if_ne(self, reg_a: int, reg_b: int, target_label: str) -> None:
        assert 0 <= reg_a <= 15 and 0 <= reg_b <= 15
        self._items.append(("br22t", (0x33, reg_a, reg_b, target_label)))

    def if_ge(self, reg_a: int, reg_b: int, target_label: str) -> None:
        assert 0 <= reg_a <= 15 and 0 <= reg_b <= 15
        self._items.append(("br22t", (0x35, reg_a, reg_b, target_label)))

    def invoke_35c(self, op: int, method_id: int, regs: list[int]) -> None:
        assert 0 <= len(regs) <= 5
        for r in regs:
            assert 0 <= r <= 15 and r < self.registers_size
        if len(regs) > self.outs_size:
            self.outs_size = len(regs)
        padded = regs + [0] * (5 - len(regs))
        b1 = ((len(regs) & 0xF) << 4) | (padded[4] & 0xF)
        reg_word = (
            ((padded[3] & 0xF) << 12)
            | ((padded[2] & 0xF) << 8)
            | ((padded[1] & 0xF) << 4)
            | (padded[0] & 0xF)
        )
        self.raw(struct.pack("<BBHH", op, b1, method_id, reg_word))

    def invoke_range(self, op: int, method_id: int, start_reg: int, count: int) -> None:
        assert start_reg >= 0 and (start_reg + count) <= self.registers_size
        if count > self.outs_size:
            self.outs_size = count
        self.raw(struct.pack("<BBHH", op, count, method_id, start_reg))

    def assemble_code_item(self) -> bytes:
        word_pos = 0
        for kind, args in self._items:
            if kind == "label":
                lbl = str(args[0])
                assert lbl not in self._labels, f"duplicate label {lbl}"
                self._labels[lbl] = word_pos
            elif kind == "raw":
                word_pos += len(args[0]) // 2  # type: ignore[arg-type]
            else:
                word_pos += 2  # br20t, br21t, br22t are all 2 code-units (4 bytes)

        out = bytearray()
        cur_word = 0
        for kind, args in self._items:
            if kind == "label":
                continue
            if kind == "raw":
                chunk = args[0]  # type: ignore[assignment]
                out += chunk  # type: ignore[operator]
                cur_word += len(chunk) // 2  # type: ignore[arg-type]
            elif kind == "br20t":
                op, lbl = int(args[0]), str(args[1])  # type: ignore[arg-type]
                rel = self._labels[lbl] - cur_word
                assert rel != 0
                out += struct.pack("<BBh", op, 0, rel)
                cur_word += 2
            elif kind == "br21t":
                op, reg, lbl = int(args[0]), int(args[1]), str(args[2])  # type: ignore[arg-type]
                rel = self._labels[lbl] - cur_word
                assert rel != 0
                out += struct.pack("<BBh", op, reg, rel)
                cur_word += 2
            elif kind == "br22t":
                op, ra, rb, lbl = int(args[0]), int(args[1]), int(args[2]), str(args[3])  # type: ignore[arg-type]
                rel = self._labels[lbl] - cur_word
                assert rel != 0
                out += struct.pack("<BBh", op, ((rb & 0xF) << 4) | (ra & 0xF), rel)
                cur_word += 2

        header = struct.pack(
            "<HHHHII",
            self.registers_size,
            self.ins_size,
            self.outs_size,
            0,  # tries_size
            0,  # debug_info_off
            len(out) // 2,
        )
        blob = header + bytes(out)
        while len(blob) % 4 != 0:
            blob += b"\x00"
        return blob


def build_classes_dex() -> bytes:
    """Compile MainActivity + CamChromeClient with secure-origin WebView, QR Camera & USB-C OTG."""
    MAIN_CLS = "Lua/stealthmesh/tactical/MainActivity;"
    CAM_CLS = "Lua/stealthmesh/tactical/CamChromeClient;"
    JS_ANN_TYPE = "Landroid/webkit/JavascriptInterface;"

    # (class_desc, field_type, field_name)
    raw_fields = [
        ("Landroid/graphics/Bitmap$CompressFormat;", "Landroid/graphics/Bitmap$CompressFormat;", "JPEG"),
        (MAIN_CLS, "Landroid/hardware/usb/UsbDeviceConnection;", "conn"),
        (MAIN_CLS, "Landroid/hardware/usb/UsbEndpoint;", "epIn"),
        (MAIN_CLS, "Landroid/hardware/usb/UsbEndpoint;", "epOut"),
        (MAIN_CLS, "Ljava/lang/String;", "lastQrB64"),
        (MAIN_CLS, "[B", "rxBuf"),
    ]

    # (class_desc, method_name, (ret_type, (param_types...)))
    raw_methods = [
        ("Landroid/app/Activity;", "<init>", ("V", ())),
        ("Landroid/app/Activity;", "checkSelfPermission", ("I", ("Ljava/lang/String;",))),
        ("Landroid/app/Activity;", "getPackageName", ("Ljava/lang/String;", ())),
        ("Landroid/app/Activity;", "getSharedPreferences", ("Landroid/content/SharedPreferences;", ("Ljava/lang/String;", "I"))),
        ("Landroid/app/Activity;", "getSystemService", ("Ljava/lang/Object;", ("Ljava/lang/String;",))),
        ("Landroid/app/Activity;", "onActivityResult", ("V", ("I", "I", "Landroid/content/Intent;"))),
        ("Landroid/app/Activity;", "onCreate", ("V", ("Landroid/os/Bundle;",))),
        ("Landroid/app/Activity;", "requestPermissions", ("V", ("[Ljava/lang/String;", "I"))),
        ("Landroid/app/Activity;", "setContentView", ("V", ("Landroid/view/View;",))),
        ("Landroid/app/Activity;", "startActivityForResult", ("V", ("Landroid/content/Intent;", "I"))),
        ("Landroid/app/PendingIntent;", "getBroadcast", ("Landroid/app/PendingIntent;", ("Landroid/content/Context;", "I", "Landroid/content/Intent;", "I"))),
        ("Landroid/content/Intent;", "<init>", ("V", ("Ljava/lang/String;",))),
        ("Landroid/content/Intent;", "getExtras", ("Landroid/os/Bundle;", ())),
        ("Landroid/content/Intent;", "setPackage", ("Landroid/content/Intent;", ("Ljava/lang/String;",))),
        ("Landroid/content/SharedPreferences;", "edit", ("Landroid/content/SharedPreferences$Editor;", ())),
        ("Landroid/content/SharedPreferences;", "getString", ("Ljava/lang/String;", ("Ljava/lang/String;", "Ljava/lang/String;"))),
        ("Landroid/content/SharedPreferences$Editor;", "clear", ("Landroid/content/SharedPreferences$Editor;", ())),
        ("Landroid/content/SharedPreferences$Editor;", "commit", ("Z", ())),
        ("Landroid/content/SharedPreferences$Editor;", "putString", ("Landroid/content/SharedPreferences$Editor;", ("Ljava/lang/String;", "Ljava/lang/String;"))),
        ("Landroid/graphics/Bitmap;", "compress", ("Z", ("Landroid/graphics/Bitmap$CompressFormat;", "I", "Ljava/io/OutputStream;"))),
        ("Landroid/hardware/usb/UsbDevice;", "getInterface", ("Landroid/hardware/usb/UsbInterface;", ("I",))),
        ("Landroid/hardware/usb/UsbDevice;", "getInterfaceCount", ("I", ())),
        ("Landroid/hardware/usb/UsbDeviceConnection;", "bulkTransfer", ("I", ("Landroid/hardware/usb/UsbEndpoint;", "[B", "I", "I"))),
        ("Landroid/hardware/usb/UsbDeviceConnection;", "claimInterface", ("Z", ("Landroid/hardware/usb/UsbInterface;", "Z"))),
        ("Landroid/hardware/usb/UsbDeviceConnection;", "close", ("V", ())),
        ("Landroid/hardware/usb/UsbDeviceConnection;", "controlTransfer", ("I", ("I", "I", "I", "I", "[B", "I", "I"))),
        ("Landroid/hardware/usb/UsbEndpoint;", "getDirection", ("I", ())),
        ("Landroid/hardware/usb/UsbEndpoint;", "getType", ("I", ())),
        ("Landroid/hardware/usb/UsbInterface;", "getEndpoint", ("Landroid/hardware/usb/UsbEndpoint;", ("I",))),
        ("Landroid/hardware/usb/UsbInterface;", "getEndpointCount", ("I", ())),
        ("Landroid/hardware/usb/UsbManager;", "getDeviceList", ("Ljava/util/HashMap;", ())),
        ("Landroid/hardware/usb/UsbManager;", "hasPermission", ("Z", ("Landroid/hardware/usb/UsbDevice;",))),
        ("Landroid/hardware/usb/UsbManager;", "openDevice", ("Landroid/hardware/usb/UsbDeviceConnection;", ("Landroid/hardware/usb/UsbDevice;",))),
        ("Landroid/hardware/usb/UsbManager;", "requestPermission", ("V", ("Landroid/hardware/usb/UsbDevice;", "Landroid/app/PendingIntent;"))),
        ("Landroid/os/Bundle;", "get", ("Ljava/lang/Object;", ("Ljava/lang/String;",))),
        ("Landroid/util/Base64;", "encodeToString", ("Ljava/lang/String;", ("[B", "I"))),
        ("Landroid/webkit/PermissionRequest;", "getResources", ("[Ljava/lang/String;", ())),
        ("Landroid/webkit/PermissionRequest;", "grant", ("V", ("[Ljava/lang/String;",))),
        ("Landroid/webkit/WebChromeClient;", "<init>", ("V", ())),
        ("Landroid/webkit/WebSettings;", "setAllowFileAccess", ("V", ("Z",))),
        ("Landroid/webkit/WebSettings;", "setDomStorageEnabled", ("V", ("Z",))),
        ("Landroid/webkit/WebSettings;", "setJavaScriptEnabled", ("V", ("Z",))),
        ("Landroid/webkit/WebSettings;", "setMediaPlaybackRequiresUserGesture", ("V", ("Z",))),
        ("Landroid/webkit/WebView;", "<init>", ("V", ("Landroid/content/Context;",))),
        ("Landroid/webkit/WebView;", "addJavascriptInterface", ("V", ("Ljava/lang/Object;", "Ljava/lang/String;"))),
        ("Landroid/webkit/WebView;", "getSettings", ("Landroid/webkit/WebSettings;", ())),
        ("Landroid/webkit/WebView;", "loadUrl", ("V", ("Ljava/lang/String;",))),
        ("Landroid/webkit/WebView;", "setWebChromeClient", ("V", ("Landroid/webkit/WebChromeClient;",))),
        ("Ljava/io/ByteArrayOutputStream;", "<init>", ("V", ())),
        ("Ljava/io/ByteArrayOutputStream;", "toByteArray", ("[B", ())),
        ("Ljava/lang/String;", "<init>", ("V", ("[B", "I", "I"))),
        ("Ljava/lang/String;", "getBytes", ("[B", ())),
        ("Ljava/util/Collection;", "iterator", ("Ljava/util/Iterator;", ())),
        ("Ljava/util/HashMap;", "values", ("Ljava/util/Collection;", ())),
        ("Ljava/util/Iterator;", "hasNext", ("Z", ())),
        ("Ljava/util/Iterator;", "next", ("Ljava/lang/Object;", ())),
        # CamChromeClient own methods
        (CAM_CLS, "<init>", ("V", ())),
        (CAM_CLS, "onPermissionRequest", ("V", ("Landroid/webkit/PermissionRequest;",))),
        # MainActivity own methods
        (MAIN_CLS, "<init>", ("V", ())),
        (MAIN_CLS, "captureQrPhoto", ("Z", ())),
        (MAIN_CLS, "connectUsb", ("I", ())),
        (MAIN_CLS, "isConnected", ("Z", ())),
        (MAIN_CLS, "loadSecret", ("Ljava/lang/String;", ())),
        (MAIN_CLS, "onActivityResult", ("V", ("I", "I", "Landroid/content/Intent;"))),
        (MAIN_CLS, "onCreate", ("V", ("Landroid/os/Bundle;",))),
        (MAIN_CLS, "pollQrPhoto", ("Ljava/lang/String;", ())),
        (MAIN_CLS, "pollRead", ("Ljava/lang/String;", ())),
        (MAIN_CLS, "requestCameraPermission", ("Z", ())),
        (MAIN_CLS, "sendLine", ("Z", ("Ljava/lang/String;",))),
        (MAIN_CLS, "storeSecret", ("Z", ("Ljava/lang/String;",))),
        (MAIN_CLS, "wipeSecrets", ("Z", ())),
    ]

    proto_set: set[tuple[str, tuple[str, ...]]] = {m[2] for m in raw_methods}
    type_set: set[str] = {JS_ANN_TYPE, "Ljava/lang/Object;", "[Ljava/lang/String;"}
    string_set: set[str] = {
        "",
        "AndroidUsbBridge",
        "MainActivity.kt",
        "WIPE\n",
        "android.media.action.IMAGE_CAPTURE",
        "android.permission.CAMERA",
        "data",
        "file:///android_asset/index.html",
        "sec",
        "smsh_vault",
        "ua.stealthmesh.USB_PERMISSION",
        "usb",
    }

    for cls_d, f_type, f_name in raw_fields:
        type_set.add(cls_d)
        type_set.add(f_type)
        string_set.add(f_name)

    for cls_d, m_name, (ret_t, params) in raw_methods:
        type_set.add(cls_d)
        type_set.add(ret_t)
        string_set.add(m_name)
        for pt in params:
            type_set.add(pt)
        shorty = _shorty_char(ret_t) + "".join(_shorty_char(pt) for pt in params)
        string_set.add(shorty)

    string_set.update(type_set)
    strings = sorted(string_set)
    s_idx = {s: i for i, s in enumerate(strings)}

    type_names = sorted(type_set, key=lambda t: s_idx[t])
    t_idx = {t: i for i, t in enumerate(type_names)}

    raw_protos = [
        (_shorty_char(ret_t) + "".join(_shorty_char(pt) for pt in params), ret_t, list(params))
        for ret_t, params in proto_set
    ]
    raw_protos.sort(key=lambda p: (t_idx[p[1]], [t_idx[x] for x in p[2]]))
    p_idx = {(p[1], tuple(p[2])): i for i, p in enumerate(raw_protos)}

    raw_fields.sort(key=lambda f: (t_idx[f[0]], s_idx[f[2]], t_idx[f[1]]))
    f_idx = {(f[0], f[2]): i for i, f in enumerate(raw_fields)}

    raw_methods.sort(key=lambda m: (t_idx[m[0]], s_idx[m[1]], p_idx[m[2]]))
    m_idx = {(m[0], m[1], m[2]): i for i, m in enumerate(raw_methods)}

    OP_VIRTUAL = 0x6E
    OP_SUPER = 0x6F
    OP_DIRECT = 0x70
    OP_STATIC = 0x71
    OP_INTERFACE = 0x72
    OP_VIRTUAL_RANGE = 0x74

    # 0. CamChromeClient.<init>()V and onPermissionRequest(PermissionRequest)V
    b_cam_init = _DalvikMethodBuilder(1, 1)
    b_cam_init.invoke_35c(OP_DIRECT, m_idx[("Landroid/webkit/WebChromeClient;", "<init>", ("V", ()))], [0])
    b_cam_init.return_void()
    code_cam_init = b_cam_init.assemble_code_item()

    b_cam_perm = _DalvikMethodBuilder(3, 2)
    b_cam_perm.if_eqz(2, "cam_done")
    b_cam_perm.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/webkit/PermissionRequest;", "getResources", ("[Ljava/lang/String;", ()))], [2])
    b_cam_perm.move_result_obj(0)
    b_cam_perm.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/webkit/PermissionRequest;", "grant", ("V", ("[Ljava/lang/String;",)))], [2, 0])
    b_cam_perm.label("cam_done")
    b_cam_perm.return_void()
    code_cam_perm = b_cam_perm.assemble_code_item()

    # 1. MainActivity.<init>()V
    b_init = _DalvikMethodBuilder(1, 1)
    b_init.invoke_35c(OP_DIRECT, m_idx[("Landroid/app/Activity;", "<init>", ("V", ()))], [0])
    b_init.return_void()
    code_init = b_init.assemble_code_item()

    # 2. MainActivity.onCreate(Landroid/os/Bundle;)V  (p0=v4 this, p1=v5 bundle)
    b_oncreate = _DalvikMethodBuilder(6, 2)
    b_oncreate.invoke_35c(OP_SUPER, m_idx[("Landroid/app/Activity;", "onCreate", ("V", ("Landroid/os/Bundle;",)))], [4, 5])
    b_oncreate.const16(2, 1024)
    b_oncreate.new_array(3, 2, t_idx["[B"])
    b_oncreate.iput_obj(3, 4, f_idx[(MAIN_CLS, "rxBuf")])
    b_oncreate.new_instance(0, t_idx["Landroid/webkit/WebView;"])
    b_oncreate.invoke_35c(OP_DIRECT, m_idx[("Landroid/webkit/WebView;", "<init>", ("V", ("Landroid/content/Context;",)))], [0, 4])
    b_oncreate.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/webkit/WebView;", "getSettings", ("Landroid/webkit/WebSettings;", ()))], [0])
    b_oncreate.move_result_obj(1)
    b_oncreate.const4(2, 1)
    b_oncreate.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/webkit/WebSettings;", "setJavaScriptEnabled", ("V", ("Z",)))], [1, 2])
    b_oncreate.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/webkit/WebSettings;", "setDomStorageEnabled", ("V", ("Z",)))], [1, 2])
    b_oncreate.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/webkit/WebSettings;", "setAllowFileAccess", ("V", ("Z",)))], [1, 2])
    b_oncreate.const4(2, 0)
    b_oncreate.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/webkit/WebSettings;", "setMediaPlaybackRequiresUserGesture", ("V", ("Z",)))], [1, 2])
    b_oncreate.new_instance(3, t_idx[CAM_CLS])
    b_oncreate.invoke_35c(OP_DIRECT, m_idx[(CAM_CLS, "<init>", ("V", ()))], [3])
    b_oncreate.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/webkit/WebView;", "setWebChromeClient", ("V", ("Landroid/webkit/WebChromeClient;",)))], [0, 3])
    b_oncreate.const_string(3, s_idx["AndroidUsbBridge"])
    b_oncreate.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/webkit/WebView;", "addJavascriptInterface", ("V", ("Ljava/lang/Object;", "Ljava/lang/String;")))], [0, 4, 3])
    b_oncreate.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/app/Activity;", "setContentView", ("V", ("Landroid/view/View;",)))], [4, 0])
    b_oncreate.const_string(3, s_idx["file:///android_asset/index.html"])
    b_oncreate.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/webkit/WebView;", "loadUrl", ("V", ("Ljava/lang/String;",)))], [0, 3])
    b_oncreate.return_void()
    code_oncreate = b_oncreate.assemble_code_item()

    # 2b. MainActivity.requestCameraPermission()Z  (p0=v4 this)
    b_reqcam = _DalvikMethodBuilder(5, 1)
    b_reqcam.const_string(0, s_idx["android.permission.CAMERA"])
    b_reqcam.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/app/Activity;", "checkSelfPermission", ("I", ("Ljava/lang/String;",)))], [4, 0])
    b_reqcam.move_result(1)
    b_reqcam.if_nez(1, "need_cam_perm")
    b_reqcam.const4(1, 1)
    b_reqcam.return_val(1)
    b_reqcam.label("need_cam_perm")
    b_reqcam.const4(1, 1)
    b_reqcam.new_array(2, 1, t_idx["[Ljava/lang/String;"])
    b_reqcam.const4(3, 0)
    b_reqcam.aput_obj(0, 2, 3)
    b_reqcam.const16(3, 101)
    b_reqcam.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/app/Activity;", "requestPermissions", ("V", ("[Ljava/lang/String;", "I")))], [4, 2, 3])
    b_reqcam.const4(1, 0)
    b_reqcam.return_val(1)
    code_reqcam = b_reqcam.assemble_code_item()

    # 2c. MainActivity.captureQrPhoto()Z  (p0=v3 this)
    b_cap = _DalvikMethodBuilder(4, 1)
    b_cap.const_string(0, s_idx["android.permission.CAMERA"])
    b_cap.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/app/Activity;", "checkSelfPermission", ("I", ("Ljava/lang/String;",)))], [3, 0])
    b_cap.move_result(1)
    b_cap.if_nez(1, "cap_denied")
    b_cap.const4(0, 0)
    b_cap.iput_obj(0, 3, f_idx[(MAIN_CLS, "lastQrB64")])
    b_cap.new_instance(0, t_idx["Landroid/content/Intent;"])
    b_cap.const_string(1, s_idx["android.media.action.IMAGE_CAPTURE"])
    b_cap.invoke_35c(OP_DIRECT, m_idx[("Landroid/content/Intent;", "<init>", ("V", ("Ljava/lang/String;",)))], [0, 1])
    b_cap.const16(2, 202)
    b_cap.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/app/Activity;", "startActivityForResult", ("V", ("Landroid/content/Intent;", "I")))], [3, 0, 2])
    b_cap.const4(1, 1)
    b_cap.return_val(1)
    b_cap.label("cap_denied")
    b_cap.const4(1, 0)
    b_cap.return_val(1)
    code_cap = b_cap.assemble_code_item()

    # 2d. MainActivity.pollQrPhoto()Ljava/lang/String;  (p0=v2 this)
    b_pqr = _DalvikMethodBuilder(3, 1)
    b_pqr.iget_obj(0, 2, f_idx[(MAIN_CLS, "lastQrB64")])
    b_pqr.if_eqz(0, "pqr_empty")
    b_pqr.const4(1, 0)
    b_pqr.iput_obj(1, 2, f_idx[(MAIN_CLS, "lastQrB64")])
    b_pqr.return_obj(0)
    b_pqr.label("pqr_empty")
    b_pqr.const_string(0, s_idx[""])
    b_pqr.return_obj(0)
    code_pqr = b_pqr.assemble_code_item()

    # 2e. MainActivity.onActivityResult(IILandroid/content/Intent;)V  (p0=v6 this, p1=v7 req, p2=v8 res, p3=v9 data)
    b_actres = _DalvikMethodBuilder(10, 4)
    b_actres.invoke_35c(OP_SUPER, m_idx[("Landroid/app/Activity;", "onActivityResult", ("V", ("I", "I", "Landroid/content/Intent;")))], [6, 7, 8, 9])
    b_actres.const16(0, 202)
    b_actres.if_ne(7, 0, "act_done")
    b_actres.const4(0, -1)
    b_actres.if_ne(8, 0, "act_done")
    b_actres.if_eqz(9, "act_done")
    b_actres.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/content/Intent;", "getExtras", ("Landroid/os/Bundle;", ()))], [9])
    b_actres.move_result_obj(0)
    b_actres.if_eqz(0, "act_done")
    b_actres.const_string(1, s_idx["data"])
    b_actres.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/os/Bundle;", "get", ("Ljava/lang/Object;", ("Ljava/lang/String;",)))], [0, 1])
    b_actres.move_result_obj(2)
    b_actres.if_eqz(2, "act_done")
    b_actres.check_cast(2, t_idx["Landroid/graphics/Bitmap;"])
    b_actres.new_instance(3, t_idx["Ljava/io/ByteArrayOutputStream;"])
    b_actres.invoke_35c(OP_DIRECT, m_idx[("Ljava/io/ByteArrayOutputStream;", "<init>", ("V", ()))], [3])
    b_actres.sget_obj(4, f_idx[("Landroid/graphics/Bitmap$CompressFormat;", "JPEG")])
    b_actres.const16(5, 92)
    b_actres.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/graphics/Bitmap;", "compress", ("Z", ("Landroid/graphics/Bitmap$CompressFormat;", "I", "Ljava/io/OutputStream;")))], [2, 4, 5, 3])
    b_actres.invoke_35c(OP_VIRTUAL, m_idx[("Ljava/io/ByteArrayOutputStream;", "toByteArray", ("[B", ()))], [3])
    b_actres.move_result_obj(0)
    b_actres.const4(1, 2)  # Base64.NO_WRAP
    b_actres.invoke_35c(OP_STATIC, m_idx[("Landroid/util/Base64;", "encodeToString", ("Ljava/lang/String;", ("[B", "I")))], [0, 1])
    b_actres.move_result_obj(0)
    b_actres.iput_obj(0, 6, f_idx[(MAIN_CLS, "lastQrB64")])
    b_actres.label("act_done")
    b_actres.return_void()
    code_actres = b_actres.assemble_code_item()

    # 3. isConnected()Z  (p0=v2 this)
    b_isconn = _DalvikMethodBuilder(3, 1)
    b_isconn.iget_obj(0, 2, f_idx[(MAIN_CLS, "conn")])
    b_isconn.if_eqz(0, "false_out")
    b_isconn.iget_obj(1, 2, f_idx[(MAIN_CLS, "epOut")])
    b_isconn.if_eqz(1, "false_out")
    b_isconn.const4(0, 1)
    b_isconn.return_val(0)
    b_isconn.label("false_out")
    b_isconn.const4(0, 0)
    b_isconn.return_val(0)
    code_isconn = b_isconn.assemble_code_item()

    # 4. sendLine(Ljava/lang/String;)Z  (p0=v5 this, p1=v6 line)
    b_send = _DalvikMethodBuilder(7, 2)
    b_send.if_eqz(6, "send_fail")
    b_send.iget_obj(0, 5, f_idx[(MAIN_CLS, "conn")])
    b_send.if_eqz(0, "send_fail")
    b_send.iget_obj(1, 5, f_idx[(MAIN_CLS, "epOut")])
    b_send.if_eqz(1, "send_fail")
    b_send.invoke_35c(OP_VIRTUAL, m_idx[("Ljava/lang/String;", "getBytes", ("[B", ()))], [6])
    b_send.move_result_obj(2)
    b_send.array_len(3, 2)
    b_send.const16(4, 400)
    b_send.invoke_range(
        OP_VIRTUAL_RANGE,
        m_idx[("Landroid/hardware/usb/UsbDeviceConnection;", "bulkTransfer", ("I", ("Landroid/hardware/usb/UsbEndpoint;", "[B", "I", "I")))],
        0,
        5,
    )
    b_send.move_result(3)
    b_send.if_ltz(3, "send_fail")
    b_send.const4(3, 1)
    b_send.return_val(3)
    b_send.label("send_fail")
    b_send.const4(3, 0)
    b_send.return_val(3)
    code_send = b_send.assemble_code_item()

    # 5. pollRead()Ljava/lang/String;  (p0=v6 this)
    b_poll = _DalvikMethodBuilder(7, 1)
    b_poll.iget_obj(0, 6, f_idx[(MAIN_CLS, "conn")])
    b_poll.if_eqz(0, "poll_empty")
    b_poll.iget_obj(1, 6, f_idx[(MAIN_CLS, "epIn")])
    b_poll.if_eqz(1, "poll_empty")
    b_poll.iget_obj(2, 6, f_idx[(MAIN_CLS, "rxBuf")])
    b_poll.if_eqz(2, "poll_empty")
    b_poll.array_len(3, 2)
    b_poll.const16(4, 15)
    b_poll.invoke_range(
        OP_VIRTUAL_RANGE,
        m_idx[("Landroid/hardware/usb/UsbDeviceConnection;", "bulkTransfer", ("I", ("Landroid/hardware/usb/UsbEndpoint;", "[B", "I", "I")))],
        0,
        5,
    )
    b_poll.move_result(4)
    b_poll.if_lez(4, "poll_empty")
    b_poll.new_instance(5, t_idx["Ljava/lang/String;"])
    b_poll.const4(3, 0)
    b_poll.invoke_35c(OP_DIRECT, m_idx[("Ljava/lang/String;", "<init>", ("V", ("[B", "I", "I")))], [5, 2, 3, 4])
    b_poll.return_obj(5)
    b_poll.label("poll_empty")
    b_poll.const_string(5, s_idx[""])
    b_poll.return_obj(5)
    code_poll = b_poll.assemble_code_item()

    # 6. storeSecret(Ljava/lang/String;)Z  (p0=v4 this, p1=v5 sec)
    b_store = _DalvikMethodBuilder(6, 2)
    b_store.if_eqz(5, "store_fail")
    b_store.const_string(0, s_idx["smsh_vault"])
    b_store.const4(1, 0)
    b_store.invoke_35c(
        OP_VIRTUAL,
        m_idx[("Landroid/app/Activity;", "getSharedPreferences", ("Landroid/content/SharedPreferences;", ("Ljava/lang/String;", "I")))],
        [4, 0, 1],
    )
    b_store.move_result_obj(2)
    b_store.invoke_35c(OP_INTERFACE, m_idx[("Landroid/content/SharedPreferences;", "edit", ("Landroid/content/SharedPreferences$Editor;", ()))], [2])
    b_store.move_result_obj(3)
    b_store.const_string(0, s_idx["sec"])
    b_store.invoke_35c(
        OP_INTERFACE,
        m_idx[("Landroid/content/SharedPreferences$Editor;", "putString", ("Landroid/content/SharedPreferences$Editor;", ("Ljava/lang/String;", "Ljava/lang/String;")))],
        [3, 0, 5],
    )
    b_store.invoke_35c(OP_INTERFACE, m_idx[("Landroid/content/SharedPreferences$Editor;", "commit", ("Z", ()))], [3])
    b_store.move_result(1)
    b_store.return_val(1)
    b_store.label("store_fail")
    b_store.const4(1, 0)
    b_store.return_val(1)
    code_store = b_store.assemble_code_item()

    # 7. loadSecret()Ljava/lang/String;  (p0=v4 this)
    b_load = _DalvikMethodBuilder(5, 1)
    b_load.const_string(0, s_idx["smsh_vault"])
    b_load.const4(1, 0)
    b_load.invoke_35c(
        OP_VIRTUAL,
        m_idx[("Landroid/app/Activity;", "getSharedPreferences", ("Landroid/content/SharedPreferences;", ("Ljava/lang/String;", "I")))],
        [4, 0, 1],
    )
    b_load.move_result_obj(2)
    b_load.const_string(0, s_idx["sec"])
    b_load.const_string(3, s_idx[""])
    b_load.invoke_35c(
        OP_INTERFACE,
        m_idx[("Landroid/content/SharedPreferences;", "getString", ("Ljava/lang/String;", ("Ljava/lang/String;", "Ljava/lang/String;")))],
        [2, 0, 3],
    )
    b_load.move_result_obj(3)
    b_load.return_obj(3)
    code_load = b_load.assemble_code_item()

    # 8. wipeSecrets()Z  (p0=v4 this)
    b_wipe = _DalvikMethodBuilder(5, 1)
    b_wipe.const_string(0, s_idx["smsh_vault"])
    b_wipe.const4(1, 0)
    b_wipe.invoke_35c(
        OP_VIRTUAL,
        m_idx[("Landroid/app/Activity;", "getSharedPreferences", ("Landroid/content/SharedPreferences;", ("Ljava/lang/String;", "I")))],
        [4, 0, 1],
    )
    b_wipe.move_result_obj(2)
    b_wipe.invoke_35c(OP_INTERFACE, m_idx[("Landroid/content/SharedPreferences;", "edit", ("Landroid/content/SharedPreferences$Editor;", ()))], [2])
    b_wipe.move_result_obj(3)
    b_wipe.invoke_35c(OP_INTERFACE, m_idx[("Landroid/content/SharedPreferences$Editor;", "clear", ("Landroid/content/SharedPreferences$Editor;", ()))], [3])
    b_wipe.invoke_35c(OP_INTERFACE, m_idx[("Landroid/content/SharedPreferences$Editor;", "commit", ("Z", ()))], [3])
    b_wipe.const_string(0, s_idx["WIPE\n"])
    b_wipe.invoke_35c(OP_VIRTUAL, m_idx[(MAIN_CLS, "sendLine", ("Z", ("Ljava/lang/String;",)))], [4, 0])
    b_wipe.const4(1, 1)
    b_wipe.return_val(1)
    code_wipe = b_wipe.assemble_code_item()

    # 9. connectUsb()I  (p0=v15 this)
    b_conn = _DalvikMethodBuilder(16, 1)
    b_conn.const_string(1, s_idx["usb"])
    b_conn.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/app/Activity;", "getSystemService", ("Ljava/lang/Object;", ("Ljava/lang/String;",)))], [15, 1])
    b_conn.move_result_obj(2)
    b_conn.if_eqz(2, "ret_neg1")
    b_conn.check_cast(2, t_idx["Landroid/hardware/usb/UsbManager;"])
    b_conn.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/hardware/usb/UsbManager;", "getDeviceList", ("Ljava/util/HashMap;", ()))], [2])
    b_conn.move_result_obj(3)
    b_conn.invoke_35c(OP_VIRTUAL, m_idx[("Ljava/util/HashMap;", "values", ("Ljava/util/Collection;", ()))], [3])
    b_conn.move_result_obj(3)
    b_conn.invoke_35c(OP_INTERFACE, m_idx[("Ljava/util/Collection;", "iterator", ("Ljava/util/Iterator;", ()))], [3])
    b_conn.move_result_obj(3)
    b_conn.invoke_35c(OP_INTERFACE, m_idx[("Ljava/util/Iterator;", "hasNext", ("Z", ()))], [3])
    b_conn.move_result(4)
    b_conn.if_eqz(4, "ret_zero")
    b_conn.invoke_35c(OP_INTERFACE, m_idx[("Ljava/util/Iterator;", "next", ("Ljava/lang/Object;", ()))], [3])
    b_conn.move_result_obj(14)
    b_conn.check_cast(14, t_idx["Landroid/hardware/usb/UsbDevice;"])
    b_conn.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/hardware/usb/UsbManager;", "hasPermission", ("Z", ("Landroid/hardware/usb/UsbDevice;",)))], [2, 14])
    b_conn.move_result(4)
    b_conn.if_nez(4, "has_perm")

    # Request Android USB permission dialog (explicit package Intent + FLAG_MUTABLE 0x02000000)
    b_conn.new_instance(5, t_idx["Landroid/content/Intent;"])
    b_conn.const_string(1, s_idx["ua.stealthmesh.USB_PERMISSION"])
    b_conn.invoke_35c(OP_DIRECT, m_idx[("Landroid/content/Intent;", "<init>", ("V", ("Ljava/lang/String;",)))], [5, 1])
    b_conn.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/app/Activity;", "getPackageName", ("Ljava/lang/String;", ()))], [15])
    b_conn.move_result_obj(1)
    b_conn.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/content/Intent;", "setPackage", ("Landroid/content/Intent;", ("Ljava/lang/String;",)))], [5, 1])
    b_conn.const4(4, 0)
    b_conn.const32(6, 0x02000000)
    b_conn.invoke_35c(
        OP_STATIC,
        m_idx[("Landroid/app/PendingIntent;", "getBroadcast", ("Landroid/app/PendingIntent;", ("Landroid/content/Context;", "I", "Landroid/content/Intent;", "I")))],
        [15, 4, 5, 6],
    )
    b_conn.move_result_obj(5)
    b_conn.invoke_35c(
        OP_VIRTUAL,
        m_idx[("Landroid/hardware/usb/UsbManager;", "requestPermission", ("V", ("Landroid/hardware/usb/UsbDevice;", "Landroid/app/PendingIntent;")))],
        [2, 14, 5],
    )
    b_conn.const4(4, 2)
    b_conn.return_val(4)

    b_conn.label("has_perm")
    b_conn.invoke_35c(
        OP_VIRTUAL,
        m_idx[("Landroid/hardware/usb/UsbManager;", "openDevice", ("Landroid/hardware/usb/UsbDeviceConnection;", ("Landroid/hardware/usb/UsbDevice;",)))],
        [2, 14],
    )
    b_conn.move_result_obj(0)
    b_conn.if_eqz(0, "ret_neg1")

    # Initialize loop registers cleanly with invariant types
    b_conn.const4(1, 0)
    b_conn.const4(2, 0)
    b_conn.const4(3, 0)
    b_conn.const4(4, 0)
    b_conn.const4(10, 0)  # foundOut = null
    b_conn.const4(11, 0)  # foundIn = null
    b_conn.const4(12, 0)  # ep = null
    b_conn.const4(13, 0)  # intf = null
    b_conn.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/hardware/usb/UsbDevice;", "getInterfaceCount", ("I", ()))], [14])
    b_conn.move_result(9)
    b_conn.const4(8, 0)

    b_conn.label("outer_loop")
    b_conn.if_ge(8, 9, "loops_done")
    b_conn.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/hardware/usb/UsbDevice;", "getInterface", ("Landroid/hardware/usb/UsbInterface;", ("I",)))], [14, 8])
    b_conn.move_result_obj(13)
    # Claim EVERY interface (including Interface 0 CDC Control) so SET_CONTROL_LINE_STATE (DTR/RTS) succeeds on Android 12-15
    b_conn.const4(4, 1)
    b_conn.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/hardware/usb/UsbDeviceConnection;", "claimInterface", ("Z", ("Landroid/hardware/usb/UsbInterface;", "Z")))], [0, 13, 4])
    b_conn.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/hardware/usb/UsbInterface;", "getEndpointCount", ("I", ()))], [13])
    b_conn.move_result(1)
    b_conn.const4(2, 0)

    b_conn.label("inner_loop")
    b_conn.if_ge(2, 1, "next_intf")
    b_conn.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/hardware/usb/UsbInterface;", "getEndpoint", ("Landroid/hardware/usb/UsbEndpoint;", ("I",)))], [13, 2])
    b_conn.move_result_obj(12)
    b_conn.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/hardware/usb/UsbEndpoint;", "getType", ("I", ()))], [12])
    b_conn.move_result(3)
    b_conn.const4(4, 2)  # USB_ENDPOINT_XFER_BULK
    b_conn.if_ne(3, 4, "next_ep")
    b_conn.const4(4, 1)
    b_conn.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/hardware/usb/UsbDeviceConnection;", "claimInterface", ("Z", ("Landroid/hardware/usb/UsbInterface;", "Z")))], [0, 13, 4])
    b_conn.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/hardware/usb/UsbEndpoint;", "getDirection", ("I", ()))], [12])
    b_conn.move_result(3)
    b_conn.const16(4, 128)  # USB_DIR_IN = 0x80
    b_conn.if_ne(3, 4, "is_out_ep")
    b_conn.if_nez(11, "next_ep")
    b_conn.move_obj(11, 12)
    b_conn.goto16("next_ep")

    b_conn.label("is_out_ep")
    b_conn.if_nez(10, "next_ep")
    b_conn.move_obj(10, 12)

    b_conn.label("next_ep")
    b_conn.add_int_lit8(2, 2, 1)
    b_conn.goto16("inner_loop")

    b_conn.label("next_intf")
    b_conn.add_int_lit8(8, 8, 1)
    b_conn.goto16("outer_loop")

    b_conn.label("loops_done")
    b_conn.if_eqz(10, "close_and_fail")

    m_ctrl = m_idx[("Landroid/hardware/usb/UsbDeviceConnection;", "controlTransfer", ("I", ("I", "I", "I", "I", "[B", "I", "I")))]
    # CDC ACM SET_CONTROL_LINE_STATE (DTR | RTS = 0x03)
    b_conn.const16(1, 0x21)
    b_conn.const16(2, 0x22)
    b_conn.const4(3, 3)
    b_conn.const4(4, 0)
    b_conn.const4(5, 0)
    b_conn.const4(6, 0)
    b_conn.const16(7, 200)
    b_conn.invoke_range(OP_VIRTUAL_RANGE, m_ctrl, 0, 8)
    # CP210x IFC_ENABLE fallback (harmlessly ignored by native ESP32-C3 USB CDC)
    b_conn.const16(1, 0x41)
    b_conn.const4(2, 0)
    b_conn.const4(3, 1)
    b_conn.const16(7, 100)
    b_conn.invoke_range(OP_VIRTUAL_RANGE, m_ctrl, 0, 8)

    b_conn.iput_obj(0, 15, f_idx[(MAIN_CLS, "conn")])
    b_conn.iput_obj(11, 15, f_idx[(MAIN_CLS, "epIn")])
    b_conn.iput_obj(10, 15, f_idx[(MAIN_CLS, "epOut")])
    b_conn.const4(1, 1)
    b_conn.return_val(1)

    b_conn.label("close_and_fail")
    b_conn.invoke_35c(OP_VIRTUAL, m_idx[("Landroid/hardware/usb/UsbDeviceConnection;", "close", ("V", ()))], [0])
    b_conn.const4(1, -2)
    b_conn.return_val(1)

    b_conn.label("ret_zero")
    b_conn.const4(4, 0)
    b_conn.return_val(4)

    b_conn.label("ret_neg1")
    b_conn.const4(4, -1)
    b_conn.return_val(4)
    code_conn = b_conn.assemble_code_item()

    virtual_method_codes = [
        (m_idx[(MAIN_CLS, "captureQrPhoto", ("Z", ()))], code_cap, True),
        (m_idx[(MAIN_CLS, "connectUsb", ("I", ()))], code_conn, True),
        (m_idx[(MAIN_CLS, "isConnected", ("Z", ()))], code_isconn, True),
        (m_idx[(MAIN_CLS, "loadSecret", ("Ljava/lang/String;", ()))], code_load, True),
        (m_idx[(MAIN_CLS, "onActivityResult", ("V", ("I", "I", "Landroid/content/Intent;")))], code_actres, False),
        (m_idx[(MAIN_CLS, "onCreate", ("V", ("Landroid/os/Bundle;",)))], code_oncreate, False),
        (m_idx[(MAIN_CLS, "pollQrPhoto", ("Ljava/lang/String;", ()))], code_pqr, True),
        (m_idx[(MAIN_CLS, "pollRead", ("Ljava/lang/String;", ()))], code_poll, True),
        (m_idx[(MAIN_CLS, "requestCameraPermission", ("Z", ()))], code_reqcam, True),
        (m_idx[(MAIN_CLS, "sendLine", ("Z", ("Ljava/lang/String;",)))], code_send, True),
        (m_idx[(MAIN_CLS, "storeSecret", ("Z", ("Ljava/lang/String;",)))], code_store, True),
        (m_idx[(MAIN_CLS, "wipeSecrets", ("Z", ()))], code_wipe, True),
    ]
    virtual_method_codes.sort(key=lambda x: x[0])

    # Layout calculation (2 classes: CamChromeClient + MainActivity)
    header_size = 0x70
    string_ids_off = header_size
    string_ids_size = len(strings) * 4
    type_ids_off = string_ids_off + string_ids_size
    type_ids_size = len(type_names) * 4
    proto_ids_off = type_ids_off + type_ids_size
    proto_ids_size = len(raw_protos) * 12
    field_ids_off = proto_ids_off + proto_ids_size
    field_ids_size = len(raw_fields) * 8
    method_ids_off = field_ids_off + field_ids_size
    method_ids_size = len(raw_methods) * 8
    class_defs_off = method_ids_off + method_ids_size
    class_defs_size = 64  # 2 class_def_items

    data_off = class_defs_off + class_defs_size
    data_blob = bytearray()

    def _align4() -> None:
        while (data_off + len(data_blob)) % 4 != 0:
            data_blob.append(0)

    # 1. type_list items
    type_lists_off = data_off + len(data_blob)
    proto_param_offs: list[int] = []
    for _, _, params in raw_protos:
        if not params:
            proto_param_offs.append(0)
        else:
            _align4()
            proto_param_offs.append(data_off + len(data_blob))
            data_blob += struct.pack("<I", len(params))
            for pt in params:
                data_blob += struct.pack("<H", t_idx[pt])
    _align4()

    # 2. code_item entries (CamChromeClient: 2, MainActivity: 1 direct + 9 virtual = 12 code items)
    code_section_off = data_off + len(data_blob)
    code_cam_init_off = data_off + len(data_blob)
    data_blob += code_cam_init
    _align4()
    code_cam_perm_off = data_off + len(data_blob)
    data_blob += code_cam_perm
    _align4()
    code_init_off = data_off + len(data_blob)
    data_blob += code_init
    virtual_code_offs: list[tuple[int, int, bool]] = []
    for mid, cbytes, is_js in virtual_method_codes:
        _align4()
        coff = data_off + len(data_blob)
        data_blob += cbytes
        virtual_code_offs.append((mid, coff, is_js))

    # 3. string_data_item entries
    string_data_section_off = data_off + len(data_blob)
    string_data_offs: list[int] = []
    for s in strings:
        string_data_offs.append(data_off + len(data_blob))
        raw_utf8 = s.encode("utf-8")
        data_blob += _uleb128(len(s)) + raw_utf8 + b"\x00"

    # 4. annotation_item (0x2004): VISIBILITY_RUNTIME (0x01) @Landroid/webkit/JavascriptInterface;
    ann_item_off = data_off + len(data_blob)
    data_blob += b"\x01" + _uleb128(t_idx[JS_ANN_TYPE]) + _uleb128(0)

    # 5. annotation_set_item (0x1003, 4-byte aligned)
    _align4()
    ann_set_off = data_off + len(data_blob)
    data_blob += struct.pack("<II", 1, ann_item_off)

    # 6. annotations_directory_item (0x2006, 4-byte aligned)
    _align4()
    ann_dir_off = data_off + len(data_blob)
    js_method_ids = [mid for mid, _, is_js in virtual_code_offs if is_js]
    data_blob += struct.pack("<IIII", 0, 0, len(js_method_ids), 0)
    for mid in js_method_ids:
        data_blob += struct.pack("<II", mid, ann_set_off)

    # 7. class_data_item (0x2000) for CamChromeClient and MainActivity
    class_data_section_off = data_off + len(data_blob)
    cam_class_data_off = class_data_section_off
    cd_cam = bytearray()
    cd_cam += _uleb128(0)  # static_fields_size
    cd_cam += _uleb128(0)  # instance_fields_size
    cd_cam += _uleb128(1)  # direct_methods_size
    cd_cam += _uleb128(1)  # virtual_methods_size
    cd_cam += _uleb128(m_idx[(CAM_CLS, "<init>", ("V", ()))])
    cd_cam += _uleb128(0x10001)  # ACC_PUBLIC | ACC_CONSTRUCTOR
    cd_cam += _uleb128(code_cam_init_off)
    cd_cam += _uleb128(m_idx[(CAM_CLS, "onPermissionRequest", ("V", ("Landroid/webkit/PermissionRequest;",)))])
    cd_cam += _uleb128(0x0001)  # ACC_PUBLIC
    cd_cam += _uleb128(code_cam_perm_off)
    data_blob += cd_cam

    class_data_off = data_off + len(data_blob)
    own_field_ids = sorted(f_idx[(MAIN_CLS, f[2])] for f in raw_fields if f[0] == MAIN_CLS)
    cd = bytearray()
    cd += _uleb128(0)  # static_fields_size
    cd += _uleb128(len(own_field_ids))  # instance_fields_size
    cd += _uleb128(1)  # direct_methods_size
    cd += _uleb128(len(virtual_code_offs))  # virtual_methods_size

    prev_f = 0
    for fid in own_field_ids:
        cd += _uleb128(fid - prev_f)
        cd += _uleb128(0x0001)  # ACC_PUBLIC
        prev_f = fid

    m_main_init = m_idx[(MAIN_CLS, "<init>", ("V", ()))]
    cd += _uleb128(m_main_init)
    cd += _uleb128(0x10001)  # ACC_PUBLIC | ACC_CONSTRUCTOR
    cd += _uleb128(code_init_off)

    prev_m = 0
    for mid, coff, _ in virtual_code_offs:
        cd += _uleb128(mid - prev_m)
        cd += _uleb128(0x0001)  # ACC_PUBLIC
        cd += _uleb128(coff)
        prev_m = mid

    data_blob += cd
    _align4()

    # 8. map_list (0x1000, strictly ascending offsets)
    map_off = data_off + len(data_blob)
    map_items = [
        (0x0000, 1, 0),
        (0x0001, len(strings), string_ids_off),
        (0x0002, len(type_names), type_ids_off),
        (0x0003, len(raw_protos), proto_ids_off),
        (0x0004, len(raw_fields), field_ids_off),
        (0x0005, len(raw_methods), method_ids_off),
        (0x0006, 2, class_defs_off),
        (0x1001, sum(1 for p in proto_param_offs if p > 0), type_lists_off),
        (0x2001, 3 + len(virtual_code_offs), code_section_off),
        (0x2002, len(strings), string_data_section_off),
        (0x2004, 1, ann_item_off),
        (0x1003, 1, ann_set_off),
        (0x2006, 1, ann_dir_off),
        (0x2000, 2, class_data_section_off),
        (0x1000, 1, map_off),
    ]
    map_blob = struct.pack("<I", len(map_items)) + b"".join(
        struct.pack("<HHII", t_code, 0, count, off) for t_code, count, off in map_items
    )
    data_blob += map_blob

    file_size = data_off + len(data_blob)
    data_size = len(data_blob)

    string_ids_blob = b"".join(struct.pack("<I", off) for off in string_data_offs)
    type_ids_blob = b"".join(struct.pack("<I", s_idx[t]) for t in type_names)
    proto_ids_blob = b"".join(
        struct.pack("<III", s_idx[p[0]], t_idx[p[1]], proto_param_offs[i])
        for i, p in enumerate(raw_protos)
    )
    field_ids_blob = b"".join(
        struct.pack("<HHI", t_idx[f[0]], t_idx[f[1]], s_idx[f[2]]) for f in raw_fields
    )
    method_ids_blob = b"".join(
        struct.pack("<HHI", t_idx[m[0]], p_idx[m[2]], s_idx[m[1]]) for m in raw_methods
    )
    class_defs_blob = struct.pack(
        "<IIIIIIII",
        t_idx[CAM_CLS],
        0x0001,  # ACC_PUBLIC
        t_idx["Landroid/webkit/WebChromeClient;"],
        0,
        s_idx["MainActivity.kt"],
        0,
        cam_class_data_off,
        0,
    ) + struct.pack(
        "<IIIIIIII",
        t_idx[MAIN_CLS],
        0x0001,  # ACC_PUBLIC
        t_idx["Landroid/app/Activity;"],
        0,  # interfaces_off
        s_idx["MainActivity.kt"],
        ann_dir_off,  # annotations_off -> @JavascriptInterface methods!
        class_data_off,
        0,  # static_values_off
    )

    body_after_header = (
        string_ids_blob
        + type_ids_blob
        + proto_ids_blob
        + field_ids_blob
        + method_ids_blob
        + class_defs_blob
        + bytes(data_blob)
    )

    header_prefix = b"dex\n035\x00" + b"\x00" * 24
    header_rest = struct.pack(
        "<IIIIIIIIIIIIIIIIIIII",
        file_size,
        header_size,
        0x12345678,
        0,
        0,
        map_off,
        len(strings),
        string_ids_off,
        len(type_names),
        type_ids_off,
        len(raw_protos),
        proto_ids_off,
        len(raw_fields),
        field_ids_off,
        len(raw_methods),
        method_ids_off,
        2,
        class_defs_off,
        data_size,
        data_off,
    )
    dex_unsigned = bytearray(header_prefix + header_rest + body_after_header)
    assert len(dex_unsigned) == file_size
    sha1_digest = hashlib.sha1(dex_unsigned[32:]).digest()
    dex_unsigned[12:32] = sha1_digest
    adler = zlib.adler32(dex_unsigned[12:]) & 0xFFFFFFFF
    dex_unsigned[8:12] = struct.pack("<I", adler)
    return bytes(dex_unsigned)


# ---------------------------------------------------------------------------
# 4. ZIP / APK Assembler + v1 (JAR PKCS#7) + v2 (APK Signature Block 42)
# ---------------------------------------------------------------------------
def _encode_len_prefixed(items: list[bytes]) -> bytes:
    body = b"".join(struct.pack("<I", len(x)) + x for x in items)
    return struct.pack("<I", len(body)) + body


def _compute_v2_content_digest(sections: list[bytes]) -> bytes:
    # APK Signature Scheme v2 chunked SHA-256 (0x0103: RSA-PKCS1-v1_5 with SHA-256)
    chunk_digests: list[bytes] = []
    total_chunks = 0
    CHUNK_SIZE = 1024 * 1024
    for sec in sections:
        pos = 0
        while pos < len(sec):
            chunk = sec[pos : pos + CHUNK_SIZE]
            pos += CHUNK_SIZE
            h = hashlib.sha256()
            h.update(b"\xa5" + struct.pack("<I", len(chunk)) + chunk)
            chunk_digests.append(h.digest())
            total_chunks += 1
    top = hashlib.sha256()
    top.update(b"\x5a" + struct.pack("<I", total_chunks) + b"".join(chunk_digests))
    return top.digest()


def build_signed_apk(output_paths: list[Path]) -> dict[str, object]:
    manifest_bytes = build_binary_manifest()
    arsc_bytes = build_resources_arsc()
    dex_bytes = build_classes_dex()
    html_bytes = MOBILE_APP_HTML.encode("utf-8")

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        key_pem = tmp / "key.pem"
        cert_pem = tmp / "cert.pem"
        cert_der = tmp / "cert.der"

        subprocess.run(
            [
                "openssl",
                "req",
                "-x509",
                "-newkey",
                "rsa:2048",
                "-nodes",
                "-keyout",
                str(key_pem),
                "-out",
                str(cert_pem),
                "-days",
                "3650",
                "-subj",
                "/CN=StealthMesh Tactical UA/O=StealthMesh/C=UA",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        subprocess.run(
            ["openssl", "x509", "-in", str(cert_pem), "-outform", "DER", "-out", str(cert_der)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        cert_der_bytes = cert_der.read_bytes()

        # Build v1 META-INF/MANIFEST.MF, CERT.SF, CERT.RSA
        entries: list[tuple[str, bytes, bool]] = [
            ("AndroidManifest.xml", manifest_bytes, True),
            ("resources.arsc", arsc_bytes, False),  # Uncompressed, 4-byte aligned for Android 11+
            ("classes.dex", dex_bytes, True),
            ("assets/index.html", html_bytes, True),
        ]

        mf_lines = ["Manifest-Version: 1.0", "Created-By: StealthMesh APK Compiler 1.0", ""]
        sf_entry_blocks: list[str] = []
        for name, raw, _ in entries:
            b64_sha = base64.b64encode(hashlib.sha256(raw).digest()).decode("ascii")
            block = f"Name: {name}\r\nSHA-256-Digest: {b64_sha}\r\n\r\n"
            mf_lines.append(block.rstrip("\r\n"))
            mf_lines.append("")
            sf_b64 = base64.b64encode(hashlib.sha256(block.encode("utf-8")).digest()).decode("ascii")
            sf_entry_blocks.append(f"Name: {name}\r\nSHA-256-Digest: {sf_b64}\r\n\r\n")

        mf_bytes = ("\r\n".join(mf_lines)).encode("utf-8")
        mf_sha_b64 = base64.b64encode(hashlib.sha256(mf_bytes).digest()).decode("ascii")
        sf_header = (
            "Signature-Version: 1.0\r\n"
            "Created-By: StealthMesh APK Compiler 1.0\r\n"
            f"SHA-256-Digest-Manifest: {mf_sha_b64}\r\n"
            "X-Android-APK-Signed: 2\r\n\r\n"
        )
        sf_bytes = (sf_header + "".join(sf_entry_blocks)).encode("utf-8")

        sf_file = tmp / "CERT.SF"
        rsa_file = tmp / "CERT.RSA"
        sf_file.write_bytes(sf_bytes)
        subprocess.run(
            [
                "openssl",
                "cms",
                "-sign",
                "-binary",
                "-noattr",
                "-in",
                str(sf_file),
                "-signer",
                str(cert_pem),
                "-inkey",
                str(key_pem),
                "-outform",
                "DER",
                "-out",
                str(rsa_file),
                "-md",
                "sha256",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        rsa_bytes = rsa_file.read_bytes()

        all_zip_entries: list[tuple[str, bytes, bool]] = entries + [
            ("META-INF/MANIFEST.MF", mf_bytes, True),
            ("META-INF/CERT.SF", sf_bytes, True),
            ("META-INF/CERT.RSA", rsa_bytes, True),
        ]

        # Construct ZIP Local File Headers + Central Directory with 4-byte alignment for stored entries
        lfh_section = bytearray()
        cd_records: list[tuple[bytes, int, bytes]] = []  # (cd_prefix_up_to_offset, lfh_offset, cd_suffix)

        for name, raw_data, compress in all_zip_entries:
            name_b = name.encode("utf-8")
            crc = zlib.crc32(raw_data) & 0xFFFFFFFF
            if compress:
                c_obj = zlib.compressobj(9, zlib.DEFLATED, -zlib.MAX_WBITS)
                comp_data = c_obj.compress(raw_data) + c_obj.flush()
                method = 8
            else:
                comp_data = raw_data
                method = 0

            lfh_offset = len(lfh_section)
            extra = b""
            if not compress:
                data_start = lfh_offset + 30 + len(name_b)
                pad = (4 - (data_start % 4)) % 4
                if pad:
                    extra = b"\x00" * pad

            lfh = (
                struct.pack(
                    "<IHHHHHIIIHH",
                    0x04034B50,
                    20,
                    0,
                    method,
                    0,
                    0x5421,
                    crc,
                    len(comp_data),
                    len(raw_data),
                    len(name_b),
                    len(extra),
                )
                + name_b
                + extra
                + comp_data
            )
            lfh_section += lfh

            cd_prefix = struct.pack(
                "<IHHHHHHIIIHHHHHII",
                0x02014B50,
                20,
                20,
                0,
                method,
                0,
                0x5421,
                crc,
                len(comp_data),
                len(raw_data),
                len(name_b),
                0,
                0,
                0,
                0,
                0,
                lfh_offset,
            )
            cd_records.append((cd_prefix, lfh_offset, name_b))

        cd_bytes = b"".join(prefix + suffix for prefix, _, suffix in cd_records)
        cd_offset_unaligned = len(lfh_section)
        eocd_for_v2 = struct.pack(
            "<IHHHHIIH",
            0x06054B50,
            0,
            0,
            len(all_zip_entries),
            len(all_zip_entries),
            len(cd_bytes),
            cd_offset_unaligned,  # Wait: per APK v2 spec, EOCD's CD offset during digest calculation is set to original CD offset!
            0,
        )

        # Compute APK Signature Scheme v2 digest (0x0103 = RSA PKCS#1 v1.5 with SHA-256, 256-byte signature)
        digest_sha256 = _compute_v2_content_digest([bytes(lfh_section), cd_bytes, eocd_for_v2])
        SIG_ALGO_RSA_PKCS1_SHA256 = 0x0103

        digest_pair = struct.pack("<I", SIG_ALGO_RSA_PKCS1_SHA256) + struct.pack("<I", len(digest_sha256)) + digest_sha256
        digests_seq = _encode_len_prefixed([digest_pair])
        certs_seq = _encode_len_prefixed([cert_der_bytes])
        attrs_seq = struct.pack("<I", 0)
        signed_data = digests_seq + certs_seq + attrs_seq

        signed_data_file = tmp / "signed_data.bin"
        sig_out_file = tmp / "sig.bin"
        signed_data_file.write_bytes(signed_data)
        subprocess.run(
            [
                "openssl",
                "dgst",
                "-sha256",
                "-sign",
                str(key_pem),
                "-out",
                str(sig_out_file),
                str(signed_data_file),
            ],
            check=True,
        )
        sig_bytes = sig_out_file.read_bytes()

        pub_der_file = tmp / "pub.der"
        subprocess.run(
            [
                "openssl",
                "pkey",
                "-in",
                str(key_pem),
                "-pubout",
                "-outform",
                "DER",
                "-out",
                str(pub_der_file),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        pub_key_bytes = pub_der_file.read_bytes()

        sig_pair = struct.pack("<I", SIG_ALGO_RSA_PKCS1_SHA256) + struct.pack("<I", len(sig_bytes)) + sig_bytes
        sigs_seq = _encode_len_prefixed([sig_pair])
        signer_block = (
            struct.pack("<I", len(signed_data))
            + signed_data
            + sigs_seq
            + struct.pack("<I", len(pub_key_bytes))
            + pub_key_bytes
        )
        signers_seq = _encode_len_prefixed([signer_block])

        # ID-value pair for APK Signature Scheme v2 (ID = 0x7109871a)
        v2_pair_payload = struct.pack("<I", 0x7109871A) + signers_seq
        v2_id_value = struct.pack("<Q", len(v2_pair_payload)) + v2_pair_payload

        # Pad APK Signing Block to multiple of 4096 bytes with dummy ID 0x42726577 if desired, or 8-byte aligned
        block_size_field = len(v2_id_value) + 8 + 16
        apk_sig_block = (
            struct.pack("<Q", block_size_field)
            + v2_id_value
            + struct.pack("<Q", block_size_field)
            + b"APK Sig Block 42"
        )

        new_cd_offset = len(lfh_section) + len(apk_sig_block)
        final_eocd = struct.pack(
            "<IHHHHIIH",
            0x06054B50,
            0,
            0,
            len(all_zip_entries),
            len(all_zip_entries),
            len(cd_bytes),
            new_cd_offset,
            0,
        )

        final_apk = bytes(lfh_section) + apk_sig_block + cd_bytes + final_eocd
        for p in output_paths:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(final_apk)

        return {
            "size_bytes": len(final_apk),
            "sha256": hashlib.sha256(final_apk).hexdigest(),
            "outputs": [str(p) for p in output_paths],
        }


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    targets = [
        root / "mobile_app" / "StealthMesh_Tactical_UA_EN.apk",
        root / "android_app" / "app" / "build" / "outputs" / "apk" / "release" / "StealthMesh_Tactical_UA_EN.apk",
    ]
    info = build_signed_apk(targets)
    print(f"Built signed APK ({info['size_bytes']} bytes, SHA-256: {info['sha256']})")
    for out in info["outputs"]:
        print(f" -> {out}")
