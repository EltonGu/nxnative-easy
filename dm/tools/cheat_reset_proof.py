"""Static reset inclusion only: not evidence of UI reachability or gameplay."""
import mmap
from pathlib import Path
import plistlib
import struct
from xml.parsers.expat import ExpatError


# Mach-O 64, arm64, MH_EXECUTE; the shipped hosts are thin arm64.
def _has_reset(image, platform):
    magic, cpu, _, kind, count, size, _, _ = struct.unpack_from('<8I', image)
    if (magic, cpu, kind) != (0xfeedfacf, 0x100000c, 2):
        return False
    pos, end = 32, 32 + size
    if end > len(image) or count > size // 8:
        return False
    found = target = False
    for _ in range(count):
        cmd, length = struct.unpack_from('<II', image, pos)
        if length < 8 or length % 8 or pos + length > end:
            return False
        if cmd == 0x32:  # LC_BUILD_VERSION; reject simulators and the other OS.
            if target or length < 24 or struct.unpack_from('<I', image, pos + 8)[0] != platform:
                return False
            target = True
        elif cmd == 0x19:  # LC_SEGMENT_64
            seg, vm, span, start, total, _, prot, nsects, _ = struct.unpack_from('<16s4Q4I', image, pos + 8)
            if length != 72 + 80 * nsects or start + total > len(image):
                return False
            for i in range(nsects):
                at = pos + 72 + 80 * i
                name, owner, addr, n, off = struct.unpack_from('<16s16sQQI', image, at)
                if name.rstrip(b'\0') != b'__dm_reset_v1':
                    continue
                flags, = struct.unpack_from('<I', image, at + 64)
                if (found or seg.rstrip(b'\0') != b'__TEXT' or owner != seg or prot != 5 or
                        not flags & 0x80000000 or flags & 0xff or n < 4 or n % 4 or off % 4 or
                        off < max(start, end) or off + n > start + total or
                        addr != vm + off - start or addr + n > vm + span or not any(image[off:off+4])):
                    return False
                found = True
        pos += length
    return found and target and pos == end


def packaged_reset_available(app_root) -> bool:
    """Check the shared host, never a guest, launcher, resource or sibling app."""
    try:
        root = Path(app_root)
        if root.is_symlink() or not root.is_dir():
            return False
        contents = root / 'Contents'
        if contents.is_dir():
            # pack_app launches dmhost for every program, not the Swift launcher.
            if contents.is_symlink() or (contents / 'MacOS').is_symlink():
                return False
            host, platform = contents / 'MacOS/dmhost', 1
        else:
            info = root / 'Info.plist'
            if info.is_symlink() or not info.is_file():
                return False
            data = plistlib.loads(info.read_bytes())
            name = data.get('CFBundleExecutable') if isinstance(data, dict) else None
            if not isinstance(name, str) or not name or Path(name).name != name or name == '..':
                return False
            host, platform = root / name, 2
        if host.is_symlink() or not host.is_file():
            return False
        with host.open('rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as image:
            return _has_reset(image, platform)
    except (OSError, ValueError, TypeError, struct.error, plistlib.InvalidFileException, ExpatError):
        return False
