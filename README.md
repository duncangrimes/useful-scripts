# useful-scripts

## Making Scripts Executable from Anywhere on Mac

1. **Add shebang line** at the top of script: `#!/usr/bin/env python3` (for conda env, use full path: activate env, then run `which python` to get path. Base env: `~/miniconda3/bin/python` or `~/anaconda3/bin/python`; named envs: `~/miniconda3/envs/env_name/bin/python`).
2. **Install requirements** (if needed): `pip install -r requirements.txt`.
3. **Make executable**: `chmod +x script.py`.
4. **Move to PATH directory**: `mv script.py ~/bin/script` (create `~/bin` if needed: `mkdir ~/bin`)
5. **Add to PATH** (if `~/bin` not in PATH): run `open -e ~/.zshrc`, add `export PATH="$HOME/bin:$PATH"` and save the file in TextEdit, then run `source ~/.zshrc` to apply changes.
6. **Run from anywhere**: Type the script name (e.g., `script`) from any directory.
