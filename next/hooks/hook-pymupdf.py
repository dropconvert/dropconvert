"""PyMuPDF without its AI page-layout models and developer files (about 50 MB we never use).
Used instead of PyInstaller's own hook, which packs everything."""
from PyInstaller.utils.hooks import collect_dynamic_libs
binaries = collect_dynamic_libs("pymupdf")
excludedimports = ["pymupdf.layout", "pymupdf4llm", "onnxruntime", "numpy"]
