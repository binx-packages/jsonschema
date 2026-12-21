# Writes ../../jsonschema_meta.bx: the JSON Schema metaschemas as BinX strings.
# The files beside this script are json-schema.org's own (2020-12, 2019-09
# and draft-07 with their vocabulary metaschemas). Run: python3 gen.py
import json, os

here = os.path.dirname(os.path.abspath(__file__))
files = [
    ("https://json-schema.org/draft/2020-12/schema", "draft/2020-12/schema"),
    ("https://json-schema.org/draft/2020-12/meta/core", "draft/2020-12/meta/core"),
    ("https://json-schema.org/draft/2020-12/meta/applicator", "draft/2020-12/meta/applicator"),
    ("https://json-schema.org/draft/2020-12/meta/unevaluated", "draft/2020-12/meta/unevaluated"),
    ("https://json-schema.org/draft/2020-12/meta/validation", "draft/2020-12/meta/validation"),
    ("https://json-schema.org/draft/2020-12/meta/meta-data", "draft/2020-12/meta/meta-data"),
    ("https://json-schema.org/draft/2020-12/meta/format-annotation", "draft/2020-12/meta/format-annotation"),
    ("https://json-schema.org/draft/2020-12/meta/format-assertion", "draft/2020-12/meta/format-assertion"),
    ("https://json-schema.org/draft/2020-12/meta/content", "draft/2020-12/meta/content"),
    ("https://json-schema.org/draft/2019-09/schema", "draft/2019-09/schema"),
    ("https://json-schema.org/draft/2019-09/meta/core", "draft/2019-09/meta/core"),
    ("https://json-schema.org/draft/2019-09/meta/applicator", "draft/2019-09/meta/applicator"),
    ("https://json-schema.org/draft/2019-09/meta/validation", "draft/2019-09/meta/validation"),
    ("https://json-schema.org/draft/2019-09/meta/meta-data", "draft/2019-09/meta/meta-data"),
    ("https://json-schema.org/draft/2019-09/meta/format", "draft/2019-09/meta/format"),
    ("https://json-schema.org/draft/2019-09/meta/content", "draft/2019-09/meta/content"),
    ("http://json-schema.org/draft-07/schema", "draft-07/schema"),
]

def lit(s):
    return "'" + s.replace("\\", "\\\\").replace("'", "\\'") + "'"

out = ["""/*
  jsonschema_meta.bx: the metaschemas of JSON Schema 2020-12, 2019-09 and
  draft 7, with their vocabularies, so `$schema` works offline.

  Written by tools/meta/gen.py from json-schema.org's files: don't edit it
  by hand. They are json-schema.org's (BSD-3-Clause, see NOTICE).
*/

// Each metaschema's URI, in the order of TEXTS.
let URIS = ["""]
for uri, _ in files:
    out.append("  " + json.dumps(uri) + ",")
out.append("]\n")
out.append("// Each metaschema, as compact JSON.")
out.append("let TEXTS = [")
for _, path in files:
    with open(os.path.join(here, path)) as f:
        doc = json.load(f)
    out.append("  " + lit(json.dumps(doc, separators=(",", ":"), ensure_ascii=False)) + ",")
out.append("]\n")
out.append("""// The text of the metaschema at `uri` (without a trailing '#'), or none.
fn text(uri: String) -> String? {
  for i in 0..URIS.len() {
    if URIS[i] == uri {
      return TEXTS[i]
    }
  }
  none
}

// Every metaschema's URI.
fn uris() -> List[String] {
  URIS
}
""")
with open(os.path.join(here, "../../jsonschema_meta.bx"), "w") as f:
    f.write("\n".join(out))
