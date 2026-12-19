# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_submodules, collect_data_files
from pathlib import Path
root=Path(SPECPATH)
a=Analysis([str(root/'app.py')],pathex=[str(root)],binaries=[],datas=[(str(root/'data'),'data'),(str(root/'icon.ico'),'.'),(str(root/'LICENSE'),'data')]+collect_data_files('winrt',includes=['**/*.pywinrt']),hiddenimports=collect_submodules('winrt'),hookspath=[],hooksconfig={},runtime_hooks=[],excludes=['wordfreq','setuptools','pytest','matplotlib','pandas','scipy','IPython'],noarchive=False,optimize=1)
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,a.binaries,a.datas,[],name='Wordle求解器',debug=False,bootloader_ignore_signals=False,strip=False,upx=False,console=False,disable_windowed_traceback=False,icon=str(root/'icon.ico'))
