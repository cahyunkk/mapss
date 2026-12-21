# Block registry data

`blocks_1.21.json` is a compact mapping of 1,060 vanilla block resource
locations to their property definitions. It was generated from
`minecraft-data` npm package **3.120.0**.

The npm package's `data.js` explicitly maps its **`1.21`** entry to
`data/pc/1.21.1/blocks.json` (and related data files). Thus the source file is
the package's own 1.21 mapping, not a silent substitution of a different
Minecraft target. The compact mapping was compared with that source and matched
all **1,060/1,060 entries** exactly. See `registry_provenance.json` for source
SHA-256 hashes and the mapping details.

The project target remains explicitly **Minecraft Java 1.21 / DataVersion
3953**. Minecraft 1.21.1 uses DataVersion 3955 and must not be silently
substituted. npm's protocol version `767` is a protocol number, not the world
DataVersion.

Source: https://registry.npmjs.org/minecraft-data/-/minecraft-data-3.120.0.tgz

This file contains block/property facts, not textures, models, or other game
assets. The validator accepts omitted properties because Minecraft/WorldEdit
fills them from defaults, but rejects unknown names, properties, and values.
