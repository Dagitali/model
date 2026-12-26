"""
:mod:`tools.build_vsix` module.

Package the bundled language client without npm or publishing.
"""

import json
import os
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZIP_DEFLATED, ZipFile

# SECTION: MAIN ENTRY POINT


root = Path(__file__).resolve().parents[1]
src = root / 'editors/vscode'
meta = json.loads((src / 'package.json').read_text())
version = meta['version']
manifest = f"""<?xml version="1.0" encoding="utf-8"?>
<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011">
<Metadata><Identity Language="en-US" Id="{meta['name']}" Version="{version}" Publisher="{meta['publisher']}"/>
<DisplayName>MODEL Language</DisplayName><Description xml:space="preserve">{meta['description']}</Description>
<Categories>Programming Languages,Snippets</Categories>
<Properties><Property Id="Microsoft.VisualStudio.Code.Engine" Value="{meta['engines']['vscode']}"/>
<Property Id="Microsoft.VisualStudio.Code.ExtensionKind" Value="workspace"/></Properties></Metadata>
<Installation><InstallationTarget Id="Microsoft.VisualStudio.Code"/></Installation><Dependencies/>
<Assets><Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true"/>
<Asset Type="Microsoft.VisualStudio.Services.Content.License" Path="extension/LICENSE.txt" Addressable="true"/>
<Asset Type="Microsoft.VisualStudio.Services.Content.Details" Path="extension/README.md" Addressable="true"/></Assets>
</PackageManifest>"""
types = """<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="js" ContentType="application/javascript"/><Default Extension="json" ContentType="application/json"/><Default Extension="md" ContentType="text/markdown"/>
<Default Extension="txt" ContentType="text/plain"/>
<Default Extension="vsixmanifest" ContentType="text/xml"/></Types>"""
for data in (manifest, types):
    ElementTree.fromstring(data)
dist = root / os.environ.get('PYTHON_DIST_DIR', 'dist')
out = dist / f'model-language-{version}.vsix'
dist.mkdir(parents=True, exist_ok=True)

# Reproducible source archives can predate the ZIP epoch of 1980.
with ZipFile(out, 'w', compression=ZIP_DEFLATED, strict_timestamps=False) as archive:
    archive.write(root / 'LICENSE', 'extension/LICENSE.txt')
    archive.write(root / 'ROADMAP.md', 'extension/ROADMAP.md')
    archive.writestr('extension.vsixmanifest', manifest)
    archive.writestr('[Content_Types].xml', types)
    for path in sorted(src.rglob('*')):
        if path.suffix in ('.json', '.md') or path.name == 'extension.js':
            if path.suffix == '.json':
                json.loads(path.read_text())
            archive.write(path, 'extension/' + path.relative_to(src).as_posix())
print(out.name)


# !SECTION
