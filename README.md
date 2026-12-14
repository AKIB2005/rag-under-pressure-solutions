# NCERT Biology dataset explorer

Requires Python 3.12.10, PyMuPDF and the original NCERT_RAG_DATA folder from the [official dataset](https://drive.google.com/drive/folders/1sBtIGsp5S-QEmpFrGldIeYEYgLQHDP06?usp=sharing). Use the public chapter manifest and registry from the [upstream project](https://github.com/opencodeiiita/RAGUnderPressure/tree/main/data), not the manifest inside the download.

From this folder in PowerShell, use a Python 3.12.10 interpreter available as python (verify with python --version):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe explore_dataset.py --dataset "NCERT_RAG_DATA" --manifest "..\RAGUnderPressure\data\manifest.json" --pages "..\RAGUnderPressure\data\pages.jsonl"
```

The run command assumes the upstream checkout is a sibling folder and the dataset is inside this project. Change all input paths to match your setup. The dataset argument is the NCERT_RAG_DATA folder itself; the manifest prefix is handled by the script. The script reports actual opened PDFs and pages and registry diagnostics. Exit status is 0 for no problems, 1 for detected inconsistencies, and 2 for unreadable or malformed input files. Keep PDFs and extracted textbook content out of Git.
