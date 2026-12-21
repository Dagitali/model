# File policies

Keep a descriptive module docstring at the start of each maintained Python package or tool module.
Preserve shebangs and encoding directives.  Run `make check-file-headers` to inspect module
overviews and `make check-required-files` to validate the exact repository paths.

[EditorConfig](../.editorconfig) supplies indentation and whitespace defaults.
[Git attributes](../.gitattributes) preserve binary artifacts.  Keep byte-sensitive examples, source
offsets and ontology headers stable.  Never run a blanket whitespace rewrite across fixtures.
Update the source before rebuilding any [generated client](../DEVELOPMENT.md).
