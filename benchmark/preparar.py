from pathlib import Path
import shutil
import sys
root=Path(__file__).resolve().parent
workspace=root.parent/'workspace'
if workspace.exists() and any(workspace.iterdir()):
    sys.exit('Workspace não vazio. Faça backup e use uma instalação limpa; nada foi alterado.')
shutil.copytree(root/'fixtures',workspace,dirs_exist_ok=True)
print('Workspace de validação preparado.')
