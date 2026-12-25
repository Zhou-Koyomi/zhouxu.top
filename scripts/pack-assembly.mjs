import { MeshoptEncoder } from "meshoptimizer/encoder";
import { MeshoptDecoder } from "meshoptimizer/decoder";
import { gzipSync } from "node:zlib";
import assert from "node:assert/strict";

// This Blender export has one tightly packed accessor per buffer view.
// Preserve all indices, normals, material names and assemblyPart extras.
export async function packAssembly(file) {
  await Promise.all([MeshoptEncoder.ready, MeshoptDecoder.ready]);
  const jsonSize = file.readUInt32LE(12);
  const doc = JSON.parse(file.subarray(20, 20 + jsonSize));
  const bin = file.subarray(28 + jsonSize);
  const extension = "EXT_meshopt_compression";
  assert.equal(doc.buffers.length, 1);
  assert.equal(doc.bufferViews.length, doc.accessors.length);
  const chunks = [];
  let length = 0;
  for (const a of doc.accessors) {
    const view = doc.bufferViews[a.bufferView];
    assert(view.buffer === 0 && !view.byteStride && !a.byteOffset && !a.sparse);
    const pos = view.byteOffset ?? 0;
    const data = bin.subarray(pos, pos + view.byteLength);
    const mode = a.type === "SCALAR" ? "INDICES" : "ATTRIBUTES";
    const stride = data.length / a.count;
    const packed = MeshoptEncoder.encodeGltfBuffer(
      new Uint8Array(data),
      a.count,
      stride,
      mode,
    );
    // Reject an export if a decoder changes even one byte.
    const check = Buffer.alloc(data.length);
    MeshoptDecoder.decodeGltfBuffer(check, a.count, stride, packed, mode);
    assert(check.equals(data), "Assembly buffer failed lossless round-trip");
    view.buffer = 1;
    view.extensions = {
      [extension]: {
        buffer: 0,
        byteOffset: length,
        byteLength: packed.length,
        byteStride: stride,
        count: a.count,
        mode,
      },
    };
    const padding = (4 - (packed.length % 4)) % 4;
    chunks.push(packed, Buffer.alloc(padding));
    length += packed.length + padding;
  }
  doc.buffers = [
    { byteLength: length },
    { byteLength: bin.length, extensions: { [extension]: { fallback: true } } },
  ];
  (doc.extensionsUsed ??= []).push(extension);
  (doc.extensionsRequired ??= []).push(extension);
  const json = Buffer.from(JSON.stringify(doc));
  const padded = Buffer.concat([
    json,
    Buffer.alloc((4 - (json.length % 4)) % 4, 32),
  ]);
  const header = Buffer.from(file.subarray(0, 20));
  header.writeUInt32LE(28 + padded.length + length, 8);
  header.writeUInt32LE(padded.length, 12);
  const binHeader = Buffer.from(file.subarray(20 + jsonSize, 28 + jsonSize));
  binHeader.writeUInt32LE(length, 0);
  return gzipSync(Buffer.concat([header, padded, binHeader, ...chunks]), {
    level: 9,
  });
}
