# Batch / Run Lists

This folder contains the survey run lists extracted directly from `Silver Survey Run List.xlsx` (650 surveys total):

| Run List File | Surveys | Description |
| :--- | :--- | :--- |
| **`all.txt`** | **650** | **All 650 surveys to run at once** |
| **`run_list_1.txt`** | 100 | S.No 1 – 100 |
| **`run_list_2.txt`** | 100 | S.No 101 – 200 |
| **`run_list_3.txt`** | 100 | S.No 201 – 300 |
| **`run_list_4.txt`** | 100 | S.No 301 – 400 |
| **`run_list_5.txt`** | 100 | S.No 401 – 500 |
| **`run_list_6.txt`** | 100 | S.No 501 – 600 |
| **`run_list_7.txt`** | 50  | S.No 601 – 650 |

## Execution Example
```bash
# Run all 650 surveys at once
python3 main.py -b batch/all.txt

# Or run by individual lists
python3 main.py -b batch/run_list_1.txt
```
The output report will be saved to:
- S3: `s3://dhms-new-stgae/DHMS/NSV/Silver/logs check/<file_stem>.xlsx`
- Local: `output/logs_check/<file_stem>.xlsx`
