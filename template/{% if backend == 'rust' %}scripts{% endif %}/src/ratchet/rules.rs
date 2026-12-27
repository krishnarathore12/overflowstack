type Marker = (&'static str, &'static [&'static str], &'static str);

const RUST: &[&str] = &[".rs"];
const SCRIPT: &[&str] = &[".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"];
const LEAN: &[&str] = &[".lean"];

pub const CODE_SUFFIXES: &[&str] = &[".rs", ".lean", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"];

pub const NOT_COUNTED: &[&str] = &[
    "scripts/*",
    ".claude/*",
    ".githooks/*",
    "frontend/src/components/ui/*",
    "frontend/src/lib/api/schema.d.ts",
    "frontend/src/routeTree.gen.ts",
];

pub const MARKERS: &[Marker] = &[
    (
        "allow attribute",
        RUST,
        r"#!?\[\s*(allow|expect)\b|\bcfg_attr\([^\]]*\b(allow|expect)\(",
    ),
    (
        "unsafe code",
        RUST,
        r"\bunsafe\s*(\{|fn\b|impl\b|trait\b|extern\b)|\bunsafe\(",
    ),
    ("formatter suppression", RUST, r"#!?\[\s*rustfmt::skip"),
    ("coverage exclusion", RUST, r"\bcoverage\(off\)"),
    (
        "skipped Rust test",
        RUST,
        r"#\[\s*ignore\b|\bcfg_attr\([^\]]*\bignore\b",
    ),
    (
        "ast-grep suppression",
        CODE_SUFFIXES,
        r"\bast-grep-ignore\b",
    ),
    ("coverage exclusion", SCRIPT, r"\b(istanbul|v8|c8) ignore\b"),
    (
        "lint disable comment",
        SCRIPT,
        r"\b(oxlint|eslint)-disable\b",
    ),
    (
        "TypeScript suppression",
        SCRIPT,
        r"@ts-(ignore|expect-error|nocheck)\b",
    ),
    (
        "design detector suppression",
        SCRIPT,
        r"\bimpeccable-disable|\bdata-impeccable-ignore\b",
    ),
    (
        "skipped or narrowed TypeScript test",
        SCRIPT,
        r"\b(it|test|describe)\.(skip|only|todo|fixme|fails|skipIf|runIf)\b|\bx(it|describe|test)\(",
    ),
    (
        "code left out of the proofs",
        &["hax.toml"],
        r"(?m)^\s*(opaque|include|exclude|default-opaques)\s*=",
    ),
    ("Lean proof hole", LEAN, r"\b(sorry|admit)\b"),
    ("Lean axiom", LEAN, r"^\s*(private\s+|protected\s+)?axiom\b"),
    (
        "Lean native evaluation",
        LEAN,
        r"\bnative_decide\b|\bdecide\s*\+native\b",
    ),
    (
        "Lean compiler override",
        LEAN,
        r"\b(implemented_by|extern|csimp)\b",
    ),
    ("Lean unsafe code", LEAN, r"\bunsafe\b"),
    ("Lean checker option", LEAN, r"\bset_option\s+debug\."),
];

pub const TEST_FILES: &[&str] = &[
    "*.test.ts",
    "*.test.tsx",
    "*.spec.ts",
    "*.spec.tsx",
    "backend/*/tests/*.rs",
    "backend/*/tests.rs",
];

pub const TEST_DEFINITIONS: &[(&[&str], &str)] = &[
    (RUST, r"#\[\s*(\w+::)*test\b"),
    (&[".ts", ".tsx"], r"\b(?:it|test)(?:\.each\([^)]*\))?\s*\("),
];

pub const SNAPSHOT_FLAGS: &str =
    r"--update-snapshots|--snapshot-update|\bINSTA_UPDATE\b|\bvitest\b[^\n]*\s(-u|--update)\b";

pub const TURNED_OFF: &str = r#"=\s*("allow"|\{[^}\n]*"allow")|^allow-[\w-]+-in-tests\s*=\s*true"#;

pub const LINT_OFF: &str = r#""([\w@/-]+)"\s*:\s*(?:\[\s*)?"(?:off|allow|warn)""#;

pub const LOWER_IS_WEAKER: &str = r"(fail[_-]under|min[_-]coverage)\D{0,4}(\d+(?:\.\d+)?)";

pub const HIGHER_IS_WEAKER: &str = r"(cognitive-complexity-threshold|too-many-arguments-threshold|too-many-lines-threshold|max-warnings|max-complexity)\D{0,4}(\d+(?:\.\d+)?)";

pub const MIGRATIONS: &[&str] = &["backend/migrations/*"];

pub const HUMAN_OWNED: &[&str] = &["*/acceptance/*", "acceptance/*"];

pub const CHECKER_CONFIG: &[&str] = &[
    "Makefile",
    "verify.mk",
    "verify.project.json",
    "rust-toolchain.toml",
    "scripts/*",
    ".claude/*",
    ".githooks/*",
    ".github/*",
    "backend/Cargo.toml",
    "backend/.cargo/*",
    "backend/clippy.toml",
    "backend/deny.toml",
    "backend/hax.toml",
    "backend/rustfmt.toml",
    "backend/sgconfig.yml",
    "backend/.ast-grep/*",
    "backend/.config/*",
    "frontend/package.json",
    "frontend/.oxlintrc*.json",
    "frontend/tsconfig*.json",
    "frontend/knip.json",
    "frontend/sgconfig.yml",
    "frontend/.ast-grep/*",
    "frontend/.impeccable/*",
    ".impeccable/*",
    "frontend/vite.config.*",
    "frontend/vitest.config.*",
    "frontend/playwright.config.*",
    "frontend/design-scan.ts",
    "frontend/detector.ts",
    "frontend/design-system.ts",
    "frontend/add-component.ts",
    "frontend/looks.ts",
    "frontend/screen-approved.ts",
    "frontend/browser-test.ts",
    "frontend/sgconfig.design.yml",
    "frontend/pnpm-workspace.yaml",
];

pub const DESIGN_SYSTEM: &[&str] = &[
    "frontend/src/index.css",
    "frontend/src/components/ui/*",
    "frontend/src/components/patterns/*",
    "frontend/src/components/design-guide.tsx",
];

pub const APPROVED_SCREENS: &[&str] = &["design/*/*.png"];
