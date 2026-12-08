// The junior evaluation (evals/junior) is a harness, not a skill, but a case
// that names a matrix row that does not exist, or lacks its grader or its
// reference fix, only fails after a run that costs a session. Check the shape
// of every case here; the graders themselves are exercised with the `none`
// and `reference` controls (evals/junior/README.md).
import { describe, expect, test } from "bun:test";
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";

const root = join(import.meta.dir, "..");
const evalDir = join(root, "evals", "junior");
const casesDir = join(evalDir, "cases");
const cases = readdirSync(casesDir).sort();
const matrix = readFileSync(join(root, "docs", "coverage-matrix.md"), "utf8");
const matrixRows = new Set([...matrix.matchAll(/^\| ([A-Z]\d+) \|/gm)].map((m) => m[1]));

describe("junior evaluation cases", () => {
  test("the C1 cases are all there, including the two added for the guided path", () => {
    for (const c of ["dup", "late", "pii", "retry", "rename", "stopped", "newpipe", "novice"]) {
      expect(cases).toContain(c);
    }
  });

  for (const name of cases) {
    describe(name, () => {
      const dir = join(casesDir, name);
      const meta = JSON.parse(readFileSync(join(dir, "case.json"), "utf8"));

      test("has every file the runner and the controls need", () => {
        for (const f of ["case.json", "setup.py", "grade.py", "reference.sh", "reference-reply.md"]) {
          expect(existsSync(join(dir, f))).toBe(true);
        }
      });

      test("case.json has a title, a defect, a prompt, and rows that exist in the coverage matrix", () => {
        for (const k of ["title", "defect", "prompt"]) expect(typeof meta[k]).toBe("string");
        expect(meta.rows.length).toBeGreaterThan(0);
        for (const r of meta.rows) expect(matrixRows.has(r)).toBe(true);
      });

      test("the prompt only uses placeholders that setup.json can fill", () => {
        // run.sh does prompt.format(**setup.json); a stray {brace} would crash the cell.
        const fields = [...meta.prompt.matchAll(/\{(\w+)\}/g)].map((m) => m[1]);
        const setup = readFileSync(join(dir, "setup.py"), "utf8");
        for (const f of fields) expect(setup).toContain(`"${f}"`);
      });

      test("the rows the case names and the rows its grader scores are the same set", () => {
        const grade = readFileSync(join(dir, "grade.py"), "utf8");
        const scored = new Set([...grade.matchAll(/g\.check\(\s*"[^"]+",\s*"([A-Z]\d+)"/g)].map((m) => m[1]));
        for (const r of meta.rows) expect(scored.has(r)).toBe(true);
        for (const r of scored) expect(meta.rows).toContain(r);
      });
    });
  }
});

describe("junior evaluation runners", () => {
  test("run-matrix.sh runs the new cases and supports trials", () => {
    const s = readFileSync(join(evalDir, "run-matrix.sh"), "utf8");
    expect(s).toContain("newpipe novice");
    expect(s).toContain("TRIALS");
    expect(s).toContain('label="$label.t$trial"');
  });

  test("the shell runners have no CR (they run in a Linux container)", () => {
    for (const f of ["run.sh", "run-all.sh", "run-matrix.sh", "regrade.sh"]) {
      expect(readFileSync(join(evalDir, f), "utf8")).not.toContain("\r");
    }
  });
});
