const fs = require("node:fs");
const path = require("node:path");
const { createExtractorFromData } = require("node-unrar-js");

async function main() {
  const [archive, destination] = process.argv.slice(2);
  if (!archive || !destination) throw new Error("Usage: node rar.cjs <archive> <destination>");

  const buffer = fs.readFileSync(archive);
  const data = Uint8Array.from(buffer).buffer;
  const extractor = await createExtractorFromData({ data });
  const extracted = extractor.extract();
  const files = [];

  for (const entry of extracted.files) {
    const name = entry.fileHeader.name.replace(/\\/g, "/");
    if (entry.fileHeader.flags.directory) continue;
    const parts = name.split("/");
    if (parts.some((part) => !part || part === ".." || part === "." || part.includes(":"))) {
      throw new Error(`Unsafe RAR member: ${name}`);
    }
    if (!entry.extraction) throw new Error(`Could not extract RAR member: ${name}`);
    const target = path.join(destination, ...parts);
    fs.mkdirSync(path.dirname(target), { recursive: true });
    fs.writeFileSync(target, Buffer.from(entry.extraction));
    files.push(name);
  }

  process.stdout.write(JSON.stringify(files));
}

main().catch((error) => {
  console.error(error.message);
  process.exitCode = 1;
});
