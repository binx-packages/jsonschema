# jsonschema

[JSON Schema](https://json-schema.org) validation for [BinX](https://github.com/binx-lang/compiler), written in BinX: drafts **2020-12**, **2019-09** and **7**, checked against every file of the official [JSON Schema Test Suite](https://github.com/json-schema-org/JSON-Schema-Test-Suite) for those drafts. It's what Go has in santhosh-tekuri/jsonschema and Rust in jsonschema-rs.

```sh
binx add github.com/binx-packages/jsonschema
```

```binx
import jsonschema
import jsonvalue

fn main() -> ! {
  let schema = jsonschema.compile(PROFILE)       // once (PROFILE is below)

  let good = jsonvalue.parse('{"provider": "TrackQC", "city": "Montreal", "interval_s": 30, "zone": {"lat": 45.5019, "lon": -73.5674}}')
  print(schema.is_valid(good))                   // true

  schema.validate_text('{"provider": "T", "city": "Toronto", "interval_s": 30.5, "zone": {"lat": 45.5}, "speed": 90}') catch e {
    print(e.message)
  }
}
```

```
true
jsonschema: the value doesn't match the schema: at '/provider': must be at least 2 characters long, not 1; at '/city': must be one of ["Montreal","Quebec","Laval","Gatineau"]; at '/interval_s': must be integer, not number; at '/zone': is missing the property lon; at '/speed': the property isn't allowed by additionalProperties
```

What it does, in short:

- **Every keyword of drafts 2020-12, 2019-09 and 7**: `$dynamicRef` and `$recursiveRef`, `unevaluatedProperties` and `unevaluatedItems`, `$vocabulary` (a custom metaschema can turn vocabularies off), `dependencies` and the array form of `items` in the older drafts, and draft 7's rule that keywords beside `$ref` are ignored.
- **References the way RFC 3986 says**: `$id` and `$anchor` (and draft 7's `#name` ids), `$ref`s across documents, JSON pointers with `~0`, `~1` and percent-encoding. Remote schemas come from a map, or from a function you give: nothing is fetched behind your back.
- **The metaschemas are built in**: each schema is checked against its metaschema before it's compiled, and custom metaschemas work.
- **Formats**: all 19 of the specification's formats, with the exact rules (leap seconds, IPv6 zones, IDNA2008 hostnames, Punycode). Your own formats too. They're annotations or assertions, as the draft and the metaschema say, or as you choose.
- **Content**: `contentEncoding` (base64), `contentMediaType` (application/json) and `contentSchema`, as annotations or checked.
- **Patterns are ECMA-262**, as the specification asks, translated to RE2 (the regex package). What RE2 can't run is refused or skipped: you choose. You can also plug in your own engine.
- **Errors say where**: the value's location, the keyword's location (through `$ref`s), the keyword's absolute URI, and a message. **Output** in the specification's `flag`, `basic` and `detailed` formats.
- **Numbers are exact**: `multipleOf: 0.1` accepts 14.9 and `1e400`, and big integers are compared digit by digit, not as floats.
- **Compile once, validate many**, from many processes at once. A `Compiler` compiles the metaschemas once for many schemas.
- **Everything is configurable**, and **every line of the package is run by its tests.**

## Contents

- [The profile used in the examples](#the-profile-used-in-the-examples)
- [Compiling](#compiling)
- [Validating](#validating)
- [Errors and output formats](#errors-and-output-formats)
- [Settings](#settings)
- [Remote references: documents and loaders](#remote-references-documents-and-loaders)
- [Formats](#formats)
- [Content](#content)
- [Patterns (regular expressions)](#patterns-regular-expressions)
- [Drafts, metaschemas and vocabularies](#drafts-metaschemas-and-vocabularies)
- [Other functions](#other-functions)
- [Choices this package makes](#choices-this-package-makes)
- [The official test suite](#the-official-test-suite)
- [Compared with Go and Rust](#compared-with-go-and-rust)
- [Speed](#speed)
- [Limits](#limits)
- [Testing](#testing)

Every example below was run; the comment after it, or the block under it, is what it printed.

## The profile used in the examples

A delivery company in Montreal checks the profile each GPS provider sends: who it is, the city, how often it reports, and the zone it covers. (Made-up providers; `fleet.example` is not a real site.)

```binx
let PROFILE = """
\{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://fleet.example/schemas/provider.json",
  "title": "GPS provider profile",
  "type": "object",
  "required": ["provider", "city", "interval_s", "zone"],
  "properties": \{
    "provider": \{"type": "string", "minLength": 2},
    "city": \{"enum": ["Montreal", "Quebec", "Laval", "Gatineau"]},
    "interval_s": \{"type": "integer", "minimum": 1, "maximum": 300},
    "contact": \{"type": "string", "format": "email"},
    "zone": \{"$ref": "#/$defs/point"}
  },
  "additionalProperties": false,
  "$defs": \{
    "point": \{
      "type": "object",
      "required": ["lat", "lon"],
      "properties": \{
        "lat": \{"type": "number", "minimum": -90, "maximum": 90},
        "lon": \{"type": "number", "minimum": -180, "maximum": 180}
      }
    }
  }
}
"""
```

(In a BinX `"""` string, `{` starts an interpolation, so the schema's braces are written `\{`. Single-quoted strings, used for the short schemas below, take `{` as it is.)

## Compiling

| Function | What it does |
|---|---|
| `jsonschema.compile(text) -> Schema!` | Compiles a schema from JSON text, with the default `Options`. |
| `jsonschema.compile_with(text, o) -> Schema!` | The same, with your `Options`. |
| `jsonschema.compile_value(v, o) -> Schema!` | Compiles a schema already parsed (a `jsonvalue.Value`). |
| `jsonschema.compiler(o) -> Compiler!` | A `Compiler`: the three built-in metaschemas compiled once, for many schemas. |
| `c.compile(text) -> Schema!`, `c.compile_value(v) -> Schema!` | Compiles with the `Compiler`'s options. |
| `jsonschema.check_schema(v, o) -> !` | Checks a schema against its metaschema only. |

A schema that can't compile fails with `Invalid`: text that isn't JSON, a schema that doesn't match its metaschema, a `$ref` to nothing, a document that can't be loaded, a pattern that isn't ECMA-262 (or that RE2 can't run, by default), an unknown format with `unknown_formats: jsonschema.RefuseUnknown`.

Compiling does all the work that doesn't depend on the value: it loads every document, resolves every `$ref`, compiles every pattern and finds each keyword's subschemas. A `Schema` is then a plain value: keep it, copy it, send it to other processes.

Checking a schema against its metaschema means compiling the metaschema first, which is most of `compile`'s time. With many schemas, make a `Compiler` once:

```binx
let c = jsonschema.compiler(jsonschema.Options())
let interval = c.compile('{"type": "integer", "multipleOf": 5}')
print(interval.is_valid(jsonvalue.parse("30")))             // true
let _ = c.compile('{"type": "decimal"}') catch e {
  print(e.message)
  interval
}
```

```
true
jsonschema: the schema doesn't match its metaschema https://json-schema.org/draft/2020-12/schema: at '/type': must be one of ["array","boolean","integer","null","number","object","string"]; at '/type': must be array, not string
```

`c.metaschemas` holds what it compiled, by URI. A schema whose `$schema` names another metaschema (a custom one) still has it compiled each time. With `validate_schema: false`, a `Compiler` compiles no metaschema.

## Validating

| Method | What it gives |
|---|---|
| `s.is_valid(v) -> Bool` | Whether the value matches. Stops at the first failure (see `short_circuit`). The fastest. |
| `s.validate(v) -> !` | Nothing, or `Invalid` with every error: the message lists them, and `e.fields` maps each value location to its messages. |
| `s.validate_text(text) -> !` | The same, from JSON text (`Invalid` when it isn't JSON). |
| `s.errors(v) -> List[Unit]` | Every error, flat, as the `basic` output lists them. Empty when the value matches. |
| `s.check(v) -> Unit` | The whole result as a tree (the `detailed` output): `valid`, then the units under it. |
| `s.output(v, form) -> jsonvalue.Value` | The specification's output format as JSON: `jsonschema.Flag`, `jsonschema.Basic` or `jsonschema.Detailed`. |
| `s.draft() -> Draft` | The draft of the schema's root: `jsonschema.Draft2020`, `Draft2019` or `Draft7`. |

```binx
schema.validate_text('{"provider": "T", "city": "Toronto", "interval_s": 30.5, "zone": {"lat": 45.5}, "speed": 90}') catch e {
  for k in e.fields.keys() {
    print("{k}: {e.fields[k] ?? ""}")
  }
}
```

```
/provider: must be at least 2 characters long, not 1
/city: must be one of ["Montreal","Quebec","Laval","Gatineau"]
/interval_s: must be integer, not number
/zone: is missing the property lon
/speed: the property isn't allowed by additionalProperties
```

`validate`'s message and fields keep the errors themselves (the leaves); `errors()` also has the keywords that failed because something under them did (`/properties` above `/properties/interval_s/minimum`).

## Errors and output formats

Each error is a `Unit`:

| Field | What it holds |
|---|---|
| `valid: Bool` | `false` for an error; in `check()`'s tree, the root says whether the value matched. |
| `keyword_location: String` | The keyword's JSON pointer from the root, through `$ref`s: `/properties/zone/$ref/required`. |
| `absolute_keyword_location: String` | The keyword's URI, in the document it's written in: `https://fleet.example/schemas/provider.json#/$defs/point/required`. |
| `instance_location: String` | The value's JSON pointer: `/zone`. Empty for the root. |
| `error: String` | The message. |
| `errors: List[Unit]` | The units under it (`check()` only). |

```binx
let bad = jsonvalue.parse('{"provider": "TrackQC", "city": "Quebec", "interval_s": 0, "zone": {"lat": 46.8139, "lon": -71.2080}}')
for u in schema.errors(bad) {
  print("{u.instance_location}  {u.keyword_location}  {u.error}")
}
print(schema.output(bad, jsonschema.Flag).encode())
print(schema.output(bad, jsonschema.Basic).encode())
print(schema.output(bad, jsonschema.Detailed).encode())
```

```
  /properties  the property interval_s doesn't match its schema
/interval_s  /properties/interval_s/minimum  must be at least 1, not 0
{"valid":false}
{"valid":false,"errors":[{"keywordLocation":"/properties","absoluteKeywordLocation":"https://fleet.example/schemas/provider.json#/properties","instanceLocation":"","error":"the property interval_s doesn't match its schema"},{"keywordLocation":"/properties/interval_s/minimum","absoluteKeywordLocation":"https://fleet.example/schemas/provider.json#/properties/interval_s/minimum","instanceLocation":"/interval_s","error":"must be at least 1, not 0"}]}
{"valid":false,"keywordLocation":"","absoluteKeywordLocation":"https://fleet.example/schemas/provider.json#","instanceLocation":"","errors":[{"valid":false,"keywordLocation":"/properties","absoluteKeywordLocation":"https://fleet.example/schemas/provider.json#/properties","instanceLocation":"","errors":[{"valid":false,"keywordLocation":"/properties/interval_s/minimum","absoluteKeywordLocation":"https://fleet.example/schemas/provider.json#/properties/interval_s/minimum","instanceLocation":"/interval_s","error":"must be at least 1, not 0"}]}]}
```

A valid value gives `{"valid":true}` in every format. An unknown format name fails with `Invalid`.

## Settings

Everything is in `jsonschema.Options`; build it with named fields, and the `with_` methods for the ones that hold functions.

| Setting | Default | What it does |
|---|---|---|
| `draft` | `jsonschema.Draft2020` | The draft of a schema without `$schema`: `Draft2020`, `Draft2019` or `Draft7`. |
| `base_uri` | `"json-schema:///"` | The URI of the schema itself, against which its relative `$id`s and `$ref`s resolve. |
| `assert_format` | `jsonschema.AsDraft` | `AsDraft`: `format` is checked in draft 7, and in 2019-09 and 2020-12 only when the metaschema turns on the format-assertion vocabulary (otherwise it's an annotation, as those drafts say). `Always`: checked in every draft. `Never`: never. |
| `unknown_formats` | `jsonschema.PassUnknown` | A format nobody knows: every value passes, or the schema is refused (`RefuseUnknown`) when the format would be checked. |
| `formats` | `{}` | Your formats, by name (`with_format`). They replace built-in ones of the same name. |
| `assert_content` | `false` | Check `contentEncoding`, `contentMediaType` and `contentSchema`, instead of keeping them as annotations. |
| `unsupported_patterns` | `jsonschema.RefusePattern` | A valid ECMA-262 pattern RE2 can't run: the schema is refused, or the keyword lets every value pass (`PassPattern`). |
| `patterns` | `none` | Your own regex engine (`with_patterns`); none: ECMA-262 through the regex package. |
| `documents` | `{}` | Schemas by URI, as JSON text (`with_document`): remote `$ref`s, custom metaschemas. |
| `loader` | `none` | A function called for a URI that is neither built in nor in `documents` (`with_loader`); none: such a `$ref` fails the compilation. |
| `validate_schema` | `true` | Check each schema against its metaschema before compiling it. |
| `max_depth` | `400` | How deep schemas may go inside each other while validating (through `$ref`s too). Deeper fails, as an endless `$ref` loop does. |
| `max_documents` | `200` | At most this many documents loaded through references. |
| `short_circuit` | `true` | `is_valid` stops at the first failure; `false` looks at everything (the result is the same). |
| `json` | `jsonvalue.Options()` | How the JSON text of `compile` and `validate_text` is read: depth, size and duplicate-key limits. |

| Method | What it sets |
|---|---|
| `o.with_loader(f: fn(String) -> String!)` | `loader`: the JSON text at a URI, or a failure. |
| `o.with_format(name, f: fn(jsonvalue.Value) -> Bool)` | One format; `f` sees the value (any type). |
| `o.with_document(uri, text)` | One document. |
| `o.with_patterns(f: fn(String) -> Matcher!)` | `patterns`: `f` gets the pattern and gives a `Matcher { test: fn(String) -> Bool }`, or `Invalid`. |

## Remote references: documents and loaders

Nothing is read from the network or the disk by itself. A `$ref` to another document finds it, in this order: the built-in metaschemas, `documents`, then the `loader`. Each document is loaded once per compilation, and at most `max_documents` of them.

```binx
// Remote schemas from a map; a real program might read files or fetch them.
fn shared(uri: String) -> String! {
  if uri == "https://fleet.example/schemas/postal.json" {
    return '{"type": "string", "pattern": "^[A-Z][0-9][A-Z] ?[0-9][A-Z][0-9]$"}'
  }
  NotFound("no schema at {uri}")
}

// A format of our own: a Quebec area code.
fn quebec_phone(v: jsonvalue.Value) -> Bool {
  let s = v.as_string() ?? ""
  s.starts_with("514-") or s.starts_with("418-") or s.starts_with("450-") or s.starts_with("819-")
}

fn main() -> ! {
  let o = jsonschema.Options(assert_format: jsonschema.Always)
    .with_loader(shared)
    .with_format("quebec-phone", quebec_phone)
    .with_document("https://fleet.example/schemas/city.json", '{"enum": ["Montreal", "Quebec", "Laval"]}')

  let schema = jsonschema.compile_with('{"properties": {"postal_code": {"$ref": "https://fleet.example/schemas/postal.json"}, "city": {"$ref": "https://fleet.example/schemas/city.json"}, "dispatch": {"format": "quebec-phone"}, "contact": {"format": "email"}}}', o)
  print(schema.is_valid(jsonvalue.parse('{"postal_code": "H2X 1Y4", "city": "Montreal", "dispatch": "514-555-0199", "contact": "dispatch@fleet.example"}')))
  for u in schema.errors(jsonvalue.parse('{"postal_code": "h2x", "city": "Toronto", "dispatch": "416-555-0199", "contact": "nobody"}')) {
    print("{u.instance_location}: {u.error}")
  }
}
```

```
true
: the properties postal_code, city, dispatch, contact don't match their schemas
/postal_code: doesn't match the schema $ref names
/postal_code: doesn't match the pattern ^[A-Z][0-9][A-Z] ?[0-9][A-Z][0-9]$
/city: doesn't match the schema $ref names
/city: must be one of ["Montreal","Quebec","Laval"]
/dispatch: isn't a valid quebec-phone
/contact: isn't a valid email
```

A loader's failure, or text that isn't JSON, fails the compilation with `Invalid` naming the URI.

## Formats

| Format | Checked as |
|---|---|
| `date-time`, `date`, `time` | RFC 3339, with leap seconds only at 23:59:60 UTC (after the offset), and the days of each month. |
| `duration` | RFC 3339 appendix A (ISO 8601): `P1DT2H`, `P4W`, ... |
| `email`, `idn-email` | RFC 5321 (quoted local parts, IP literals); RFC 6531 for `idn-email`. |
| `hostname`, `idn-hostname` | RFC 1123; RFC 5890-5893 (IDNA2008) for `idn-hostname`, with Punycode `xn--` labels decoded and checked. |
| `ipv4`, `ipv6` | Dotted decimal without leading zeros; RFC 4291 with `::` and an IPv4 tail. |
| `uri`, `uri-reference`, `iri`, `iri-reference` | RFC 3986; RFC 3987 for the IRIs. |
| `uri-template` | RFC 6570. |
| `uuid` | RFC 4122, any version. |
| `json-pointer`, `relative-json-pointer` | RFC 6901; the relative JSON pointer draft. |
| `regex` | ECMA-262 (the same reader as `pattern`). |

A format applies to strings only; other types pass. An unknown format passes, or fails the compilation with `unknown_formats: jsonschema.RefuseUnknown`.

The checks can be used alone:

```binx
print(jsonschema.check_format("date-time", "2026-06-24T09:30:00-04:00"))    // true
print(jsonschema.check_format("idn-hostname", "québec.example"))           // true
print(jsonschema.format_names().join(", "))
// date-time, date, time, duration, email, idn-email, hostname, idn-hostname, ipv4, ipv6, uri, uri-reference, iri, iri-reference, uri-template, uuid, json-pointer, relative-json-pointer, regex
```

`check_format` gives `true` for a name it doesn't know.

## Content

`contentEncoding`, `contentMediaType` and `contentSchema` are annotations by default (as 2019-09 and 2020-12 say). With `assert_content: true`, a string must decode as `base64` (the one encoding known), be JSON when the media type is `application/json` (the one media type known), and that JSON must match `contentSchema`. Other encodings and media types pass.

## Patterns (regular expressions)

`pattern`, `patternProperties` and the `regex` format are ECMA-262 regular expressions, read with the `u` flag as 2020-12 asks. Each is checked against ECMA-262's grammar, then rewritten for RE2 (the regex package): `.` stops at `\r`, U+2028 and U+2029 too, `\s` takes Unicode's spaces, `[]` matches nothing and `[^]` anything, and `\cX`, `\uXXXX`, `\u{...}` become the characters. `\d` and `\w` stay ASCII, as in ECMA-262. Patterns aren't anchored: `"pattern": "^H"` checks the start.

**Refused, because RE2 can't run them** (the pattern is valid ECMA-262, but unsupported):

- lookahead and lookbehind: `(?=...)`, `(?!...)`, `(?<=...)`, `(?<!...)`;
- backreferences: `\1`, `\k<name>`;
- repetition counts over 1000: `a{1001}`;
- anything else the regex package refuses to compile (an `\p{...}` name it doesn't know, for one).

**Invalid ECMA-262** (always refused, whatever the setting): an unclosed group or class, a lone `{` or `}` or `]`, an escape ECMA-262 doesn't know in `u` mode (`\a`, `\-` outside a class), a range out of order, an unknown `\p` property, a quantifier with nothing to repeat, and so on. The message says which.

What happens to an unsupported pattern is `unsupported_patterns`:

```binx
let _ = jsonschema.compile('{"pattern": "^(?!Toronto)"}') catch e {
  print(e.message)          // jsonschema: the pattern ^(?!Toronto) can't be run: lookahead and lookbehind
  interval
}
let lenient = jsonschema.compile_with('{"pattern": "^(?!Toronto)"}', jsonschema.Options(unsupported_patterns: jsonschema.PassPattern))
print(lenient.is_valid(jsonvalue.parse('"Toronto"')))      // true
```

With `"ignore"`, the `pattern` keyword passes every string, a `patternProperties` entry matches no property name, and the `regex` format still says such a pattern is valid. To run lookaround or backreferences, plug in an engine that has them with `with_patterns`.

## Drafts, metaschemas and vocabularies

A schema's `$schema` picks its draft: `https://json-schema.org/draft/2020-12/schema`, `https://json-schema.org/draft/2019-09/schema` or `http://json-schema.org/draft-07/schema#`. Without one, `Options.draft` does. Each embedded resource (a subschema with its own `$id`) may name its own `$schema`.

```binx
let seven = jsonschema.compile_with('{"items": [{"type": "string"}], "additionalItems": false}', jsonschema.Options(draft: jsonschema.Draft7))
print("{seven.draft().text()} {seven.is_valid(jsonvalue.parse('["Laval", 2]'))}")      // draft-07 false
```

A custom metaschema is a document (`documents` or the loader). Its `$vocabulary` turns vocabularies on and off: a schema whose metaschema leaves out the validation vocabulary ignores `type`, `minimum` and the rest, and one that names the format-assertion vocabulary checks formats (with `assert_format: jsonschema.AsDraft`). A required vocabulary this package doesn't know fails the compilation; an optional one is ignored. A metaschema can name another metaschema as its own: the chain is followed.

`metaschema_uri(draft)` gives a draft's metaschema URI. A draft that arrives as text is `jsonschema.Draft.from("2019-09")`.

## Other functions

| Function | What it does |
|---|---|
| `jsonschema.resolve_uri(base, ref) -> String` | RFC 3986 section 5: a reference against a base URI, with dot segments removed. |
| `jsonschema.metaschema_uri(draft) -> String` | The URI of a draft's metaschema. |
| `jsonschema.format_names() -> List[String]` | The formats checked here. |
| `jsonschema.check_format(name, s) -> Bool` | One format's check. |

```binx
print(jsonschema.resolve_uri("https://fleet.example/schemas/fleet.json", "../shared/point.json#lat"))   // https://fleet.example/shared/point.json#lat
print(jsonschema.metaschema_uri(jsonschema.Draft2019))   // https://json-schema.org/draft/2019-09/schema
jsonschema.check_schema(jsonvalue.parse('{"minimum": "five"}'), jsonschema.Options()) catch e {
  print(e.message)   // jsonschema: the schema doesn't match its metaschema https://json-schema.org/draft/2020-12/schema: at '/minimum': must be number, not string
}
```

## Choices this package makes

Where the specification leaves room, or the work needed a decision, this is what was chosen:

- **The default base URI is `json-schema:///`**, so a schema without `$id` can still use relative `$ref`s between its parts. Set `base_uri` to the file's real URI if you load siblings by relative path.
- **Formats**: checked in draft 7, annotations in 2019-09 and 2020-12 unless the metaschema asks for them (`assert_format: jsonschema.AsDraft`). The suite's optional format tests are run with `Always`.
- **Unknown formats pass** (the specification allows both). `unknown_formats: jsonschema.RefuseUnknown` refuses them.
- **Content is an annotation** by default; `assert_content` checks it.
- **IDNA2008 is approximated where full Unicode tables would be needed**: the contextual rules (ZWJ, ZWNJ, middle dot, Greek and Hebrew signs, Katakana middle dot, Arabic digits), the virama list and the joining types are written out from Unicode 15; the Bidi rule uses Unicode categories through the regex package. There is no UTS #46 mapping: a hostname is checked as written, not lower-cased or NFC-normalized first (only the ideographic and full-width dots U+3002, U+FF0E and U+FF61 are taken as dots).
- **`$recursiveRef`** (2019-09) goes to the outermost schema in the dynamic scope with `$recursiveAnchor: true`, as the 2019-09 text says; `$dynamicRef` to the outermost one with the matching `$dynamicAnchor`, when the reference's own target has one too.
- **`unevaluatedProperties` and `unevaluatedItems`** see the annotations of every valid subschema at the same value, through `$ref`, `allOf`, `anyOf`, `oneOf`, `if`/`then`/`else`, `dependentSchemas` and `contains`, as the specification says. Annotations are only collected under schemas that use them, so the rest pays nothing.
- **Numbers**: `minimum` and the like compare exactly (no float rounding for long numbers); `multipleOf` is exact for any decimal, and `1.0` is an integer for `type: "integer"`.
- **Endless loops** (a `$ref` to itself with no value change) stop at `max_depth` with an error, and never hang.
- **Errors**: one message per failing keyword, in English, with the value it saw (cut at 80 characters).

## The official test suite

`tests/suite_test.bx` runs **every file** of the [JSON Schema Test Suite](https://github.com/json-schema-org/JSON-Schema-Test-Suite) for drafts 2020-12, 2019-09 and 7, in `tests/data/` (MIT license, `tests/data/LICENSE`), `optional/` and `optional/format/` included. Its remotes are served at `http://localhost:1234/` through a loader that reads `tests/data/remotes/`.

| Draft | Files | Groups | Tests | Pass | Skipped | Failing |
|---|---|---|---|---|---|---|
| 2020-12 | 80 | 464 | 2,374 | 2,374 | 0 | 0 |
| 2019-09 | 78 | 451 | 2,329 | 2,329 | 0 | 0 |
| 7 | 64 | 324 | 1,877 | 1,877 | 0 | 0 |

Every schema is also checked against its metaschema (`validate_schema: true`). `optional/format/` runs with `assert_format: jsonschema.Always`, and `optional/content` with `assert_content: true`: they test those optional behaviours. Nothing is skipped and nothing fails, the ECMA-262 regex tests (`optional/ecmascript-regex`), the big numbers (`optional/bignum`) and the IDN hostnames included.

## Compared with Go and Rust

Against [santhosh-tekuri/jsonschema](https://github.com/santhosh-tekuri/jsonschema) v6 and [xeipuuv/gojsonschema](https://github.com/xeipuuv/gojsonschema) (Go), and [jsonschema-rs](https://github.com/Stranger6667/jsonschema) (Rust):

| | this package | santhosh v6 | gojsonschema | jsonschema-rs |
|---|---|---|---|---|
| Draft 2020-12, 2019-09 | yes | yes | no | yes |
| Draft 7 | yes | yes | yes | yes |
| Drafts 4 and 6 | **no** | yes | yes | yes |
| Whole official suite passes | yes (optional included) | yes | no (old drafts) | yes, almost all |
| `$vocabulary`, custom metaschemas | yes | yes | no | yes |
| Formats as assertions, configurable | yes, 19 | yes | yes, fewer | yes |
| Custom formats | yes | yes | yes | yes |
| Content checks (base64, JSON) | yes, optional | yes, optional, pluggable | no | yes, pluggable |
| Custom content encodings and media types | **no** | yes | no | yes |
| Custom keywords and vocabularies | **no** | yes | no | yes |
| Regex: lookaround, backreferences | **no** (RE2; pluggable engine) | no (RE2; pluggable) | no | yes (fancy-regex) |
| Output: flag, basic, detailed | yes | yes | no | yes |
| Output: verbose, annotations collected | **no** | no | no | yes |
| Error locations (instance, keyword, absolute) | yes | yes | partly | yes |
| Typed error kinds (not just messages) | **no** | yes | yes | yes |
| Localized messages | **no** | yes (x/text) | yes | no |
| Loading from files and HTTP built in | **no** (your loader) | yes | yes | yes |
| YAML documents | **no** | yes | no | no |
| Exact big numbers | yes | yes (big.Rat) | partly | with a feature |
| Compile once, use from many threads | yes (processes) | yes | yes | yes |

What the others have that this package lacks:

- **Drafts 4 and 6.** Old drafts are still met in older OpenAPI files.
- **Custom keywords and vocabularies**: santhosh v6 and jsonschema-rs let a program add its own keywords with their own validation.
- **Custom content encodings and media types**: only base64 and application/json are known here.
- **Lookaround and backreferences**, which jsonschema-rs runs with fancy-regex. Here they're refused or skipped (see [Patterns](#patterns-regular-expressions)); `with_patterns` can plug in another engine.
- **Typed errors**: the others give an error kind to switch on (`minimum`, `required`, ...) with its parameters. Here each error has its locations and an English message; the keyword is the last part of `keyword_location`.
- **Localized messages** (santhosh v6, gojsonschema).
- **Annotation output** (the `verbose` format, collected `title`/`default`/... values): jsonschema-rs.
- **Built-in file and HTTP loaders**, and YAML: here a loader is a function you write, so nothing is fetched without you choosing it.

## Speed

The same work in BinX and in Go's santhosh-tekuri/jsonschema v6.0.3, on the same input, on an Apple M1. The schema is `bench/profile.schema.json`: a fleet of GPS provider profiles (`$ref`, `enum`, `pattern`, `format`, `multipleOf`, `patternProperties`, `additionalProperties`, `unevaluatedProperties`, `uniqueItems`). The fleet is `bench/fleet.json`, 500 made-up profiles (290 KB, written by `bench/make_input.py`). `binx bench` runs `bench/jsonschema_bench.bx`; `cd bench/go && go test -bench .` runs the Go side.

A BinX benchmark can't keep a value between calls, so each one compiles its schema and reads its input, then repeats the work 100 times (10 for the fleet); the numbers below have that setup (timed alone in `setup profile` and `setup fleet`) taken out. The default row is `binx bench`; the tuned row is `binx bench --unchecked`, the build without array bounds and overflow checks.

| Benchmark | BinX | BinX `--unchecked` | Go santhosh v6 |
|---|---|---|---|
| compile the schema, metaschema checked (with a `Compiler`) | 0.48 ms | 0.37 ms | 0.27 ms |
| compile the schema, metaschema compiled too (`compile`) | 1.90 ms | 1.73 ms | – (Go keeps the metaschemas in globals) |
| validate one valid profile | 23.6 µs | 23.1 µs | 22.1 µs |
| validate one broken profile, list every error | 46.8 µs | 46.2 µs | 40.9 µs |
| validate the fleet, 500 profiles | 8.5 ms | 8.15 ms | 8.86 ms |

Validation ties Go: the fleet is a little faster, a single profile within 5%, and listing errors within 15%. Compiling is slower: about 1.4 times Go's with a `Compiler`. Without one, each `compile` also compiles the 2020-12 metaschema (eight documents), which is most of its 1.9 ms. Go keeps compiled metaschemas in package globals; BinX has no mutable globals, so the `Compiler` is how to keep them.

## Limits

- **No drafts 4 and 6**, and no custom keywords (see [Compared with Go and Rust](#compared-with-go-and-rust)).
- **Patterns run on RE2**: no lookaround, no backreferences, no counts over 1000.
- **IDNA2008 without UTS #46 mapping**, and with tables written out from Unicode 15 rather than generated (see [Choices](#choices-this-package-makes)).
- **`max_depth`** (400) bounds how deep validation goes, and so how deep a value can be checked through a recursive schema; raise it for deeper data.
- **Nothing is fetched**: remote `$ref`s need `documents` or a `loader`.

## Testing

```sh
./test.sh                 # binx test --coverage --min 100: every line runs
binx bench                # bench/jsonschema_bench.bx
binx bench --unchecked
cd bench/go && go test -bench . -benchmem
```

- `tests/suite_test.bx`: the official suite, every file of three drafts (above).
- `tests/api_test.bx`: the API on the GPS provider profile: settings, loaders, errors and output formats, URIs (RFC 3986's own examples), custom metaschemas, exact numbers, short-circuits, many processes.
- `tests/jsonschema_format_test.bx`, `tests/jsonschema_ecma_test.bx`: formats and patterns beyond the suite.

`tools/meta/gen.py` writes `checking/meta.bx`, the built-in metaschemas, from the JSON files beside it.

## License

Apache-2.0 (see LICENSE). The test suite in `tests/data/` is MIT (see NOTICE).
