# Batch Folder Specifications

Place batch `.txt` files containing survey identifiers in this directory.

## Supported Formats

Each line defines a survey by:
1. `zone` (Optional if auto-discovery is enabled)
2. `phase`
3. `cycle`
4. `upc`

### Supported Separators
- Comma: `zone,phase,cycle,upc` or `,phase,cycle,upc`
- Tab: `zone\tphase\tcycle\tupc`
- Whitespace: `B 1 2 N_02001_02008_RJ`

Lines starting with `#` and empty lines are automatically ignored.

### Recommended Batch Size
- Typically **20 surveys** per batch file. The script processes each survey sequentially or in worker pools.

### Output Destination
For a batch file named `sample_batch_20.txt`, the generated output will be saved to:
- S3: `s3://dhms-new-stgae/DHMS/NSV/Silver/logs check/sample_batch_20.xlsx`
- Local: `output/logs_check/sample_batch_20.xlsx`
