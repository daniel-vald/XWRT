const encoder = new TextEncoder();
const crcTable = Uint32Array.from({ length: 256 }, (_, value) => {
    for (let bit = 0; bit < 8; bit++)
        value = (value >>> 1) ^ ((value & 1) ? 0xedb88320 : 0);
    return value;
});

function crc32(data) {
    let crc = 0xffffffff;
    for (let i = 0; i < data.length; i++)
        crc = (crc >>> 8) ^ crcTable[(crc ^ data[i]) & 255];
    return (crc ^ 0xffffffff) >>> 0;
}

export function zipFiles(files, now) {
    const localParts = [];
    const directoryParts = [];
    const date = ((now.getUTCFullYear() - 1980) << 9) | ((now.getUTCMonth() + 1) << 5) | now.getUTCDate();
    const time = (now.getUTCHours() << 11) | (now.getUTCMinutes() << 5) | (now.getUTCSeconds() >> 1);
    let offset = 0;
    let directoryLength = 0;

    for (const file of files) {
        const name = encoder.encode(file.name);
        const contents = encoder.encode(file.contents);
        const checksum = crc32(contents);
        const local = new DataView(new ArrayBuffer(30));
        local.setUint32(0, 0x04034b50, true);
        local.setUint16(4, 20, true);
        local.setUint16(10, time, true);
        local.setUint16(12, date, true);
        local.setUint32(14, checksum, true);
        local.setUint32(18, contents.length, true);
        local.setUint32(22, contents.length, true);
        local.setUint16(26, name.length, true);
        localParts.push(local.buffer, name, contents);

        const central = new DataView(new ArrayBuffer(46));
        central.setUint32(0, 0x02014b50, true);
        central.setUint16(4, 20, true);
        central.setUint16(6, 20, true);
        central.setUint16(12, time, true);
        central.setUint16(14, date, true);
        central.setUint32(16, checksum, true);
        central.setUint32(20, contents.length, true);
        central.setUint32(24, contents.length, true);
        central.setUint16(28, name.length, true);
        central.setUint32(42, offset, true);
        directoryParts.push(central.buffer, name);

        offset += local.byteLength + name.length + contents.length;
        directoryLength += central.byteLength + name.length;
    }

    const end = new DataView(new ArrayBuffer(22));
    end.setUint32(0, 0x06054b50, true);
    end.setUint16(8, files.length, true);
    end.setUint16(10, files.length, true);
    end.setUint32(12, directoryLength, true);
    end.setUint32(16, offset, true);
    return new Blob([...localParts, ...directoryParts, end.buffer], { type: 'application/zip' });
}
