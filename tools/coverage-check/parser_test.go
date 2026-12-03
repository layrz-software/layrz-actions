package main

import (
	"os"
	"path/filepath"
	"testing"
)

func TestParseJacoco(t *testing.T) {
	// Create a temporary directory for test fixtures
	tmpDir := t.TempDir()

	// Test 1: Valid JaCoCo XML file
	validXML := `<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE report PUBLIC "-//JACOCO//DTD Report 1.1//EN" "report.dtd">
<report name="example">
  <counter type="INSTRUCTION" missed="10" covered="90"/>
  <counter type="LINE" missed="5" covered="15"/>
  <counter type="METHOD" missed="2" covered="8"/>
</report>`

	validPath := filepath.Join(tmpDir, "valid.xml")
	if err := os.WriteFile(validPath, []byte(validXML), 0644); err != nil {
		t.Fatalf("failed to write valid XML: %v", err)
	}

	data := parseJacoco(validPath, "Kotlin/Android", "🤖")
	if !data.Available {
		t.Errorf("expected Available=true, got false")
	}
	if data.LinesHit != 15 {
		t.Errorf("expected LinesHit=15, got %d", data.LinesHit)
	}
	if data.LinesTotal != 20 {
		t.Errorf("expected LinesTotal=20, got %d", data.LinesTotal)
	}
	expectedPct := 75.0
	if data.Pct != expectedPct {
		t.Errorf("expected Pct=%.1f, got %.1f", expectedPct, data.Pct)
	}
	if data.Language != "Kotlin/Android" {
		t.Errorf("expected Language=Kotlin/Android, got %s", data.Language)
	}
	if data.Icon != "🤖" {
		t.Errorf("expected Icon=🤖, got %s", data.Icon)
	}

	// Test 2: Missing file
	data = parseJacoco("/nonexistent/path/file.xml", "Kotlin/Android", "🤖")
	if data.Available {
		t.Errorf("expected Available=false for missing file, got true")
	}

	// Test 3: Zero coverage
	zeroXML := `<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE report PUBLIC "-//JACOCO//DTD Report 1.1//EN" "report.dtd">
<report name="example">
  <counter type="LINE" missed="10" covered="0"/>
</report>`

	zeroPath := filepath.Join(tmpDir, "zero.xml")
	if err := os.WriteFile(zeroPath, []byte(zeroXML), 0644); err != nil {
		t.Fatalf("failed to write zero XML: %v", err)
	}

	data = parseJacoco(zeroPath, "Kotlin/Android", "🤖")
	if !data.Available {
		t.Errorf("expected Available=true for zero coverage, got false")
	}
	if data.Pct != 0.0 {
		t.Errorf("expected Pct=0.0 for zero coverage, got %.1f", data.Pct)
	}

	// Test 4: Full coverage
	fullXML := `<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE report PUBLIC "-//JACOCO//DTD Report 1.1//EN" "report.dtd">
<report name="example">
  <counter type="LINE" missed="0" covered="100"/>
</report>`

	fullPath := filepath.Join(tmpDir, "full.xml")
	if err := os.WriteFile(fullPath, []byte(fullXML), 0644); err != nil {
		t.Fatalf("failed to write full XML: %v", err)
	}

	data = parseJacoco(fullPath, "Kotlin/Android", "🤖")
	if !data.Available {
		t.Errorf("expected Available=true for full coverage, got false")
	}
	if data.Pct != 100.0 {
		t.Errorf("expected Pct=100.0 for full coverage, got %.1f", data.Pct)
	}
}

func TestParseLcov(t *testing.T) {
	// Create a temporary directory for test fixtures
	tmpDir := t.TempDir()

	// Test 1: Valid lcov.info file
	validLcov := `DA:1,1
DA:2,0
DA:3,1
DA:4,1
DA:5,0
end_of_record`

	validPath := filepath.Join(tmpDir, "valid.info")
	if err := os.WriteFile(validPath, []byte(validLcov), 0644); err != nil {
		t.Fatalf("failed to write valid lcov: %v", err)
	}

	data := parseLcov(validPath, "Swift", "🍎")
	if !data.Available {
		t.Errorf("expected Available=true, got false")
	}
	if data.LinesHit != 3 {
		t.Errorf("expected LinesHit=3, got %d", data.LinesHit)
	}
	if data.LinesTotal != 5 {
		t.Errorf("expected LinesTotal=5, got %d", data.LinesTotal)
	}
	expectedPct := 60.0
	if data.Pct != expectedPct {
		t.Errorf("expected Pct=%.1f, got %.1f", expectedPct, data.Pct)
	}

	// Test 2: Missing file
	data = parseLcov("/nonexistent/path/file.info", "Swift", "🍎")
	if data.Available {
		t.Errorf("expected Available=false for missing file, got true")
	}
}

// TestParseLcovRust parses the lcov layout produced by `cargo llvm-cov --lcov`, which also has
// FN/FNDA/FNF/FNH/BRF/BRH/LF/LH records and per-line hit counts above 1. Only DA records count.
func TestParseLcovRust(t *testing.T) {
	rustLcov := `SF:/work/src/lib.rs
FN:21,_RNvNtCs_7covdemo5testss_4adds
FN:10,_RNvCs_7covdemo8untested
FN:1,_RNvCs_7covdemo6tested
FNDA:1,_RNvNtCs_7covdemo5testss_4adds
FNDA:0,_RNvCs_7covdemo8untested
FNDA:2,_RNvCs_7covdemo6tested
FNF:3
FNH:2
DA:1,2
DA:2,2
DA:3,2
DA:4,1
DA:6,1
DA:8,2
DA:10,0
DA:11,0
DA:12,0
DA:13,0
DA:14,0
DA:21,1
DA:22,1
DA:23,1
DA:24,1
BRF:0
BRH:0
LF:15
LH:10
end_of_record
`
	path := filepath.Join(t.TempDir(), "lcov.info")
	if err := os.WriteFile(path, []byte(rustLcov), 0644); err != nil {
		t.Fatalf("failed to write rust lcov: %v", err)
	}

	data := parseLcov(path, "Rust", "🦀")
	if !data.Available {
		t.Fatalf("expected Available=true, got false")
	}
	if data.LinesHit != 10 || data.LinesTotal != 15 {
		t.Errorf("expected 10/15 lines, got %d/%d", data.LinesHit, data.LinesTotal)
	}
	if data.Language != "Rust" || data.Icon != "🦀" {
		t.Errorf("unexpected label %q %q", data.Language, data.Icon)
	}
	if got := data.Pct; got < 66.66 || got > 66.67 {
		t.Errorf("expected Pct≈66.67, got %.4f", got)
	}
}

// TestParseLcovRustMultiFile uses a hand-written sample in the record layout `cargo llvm-cov
// --lcov` emits (TN/SF/FN/FNDA/FNF/FNH/DA/LF/LH/end_of_record), with several files, one of them
// without any covered line. Totals must be summed across files.
func TestParseLcovRustMultiFile(t *testing.T) {
	sample := `TN:
SF:/work/src/lib.rs
FN:3,_RNvCs_4demo3foo
FNDA:4,_RNvCs_4demo3foo
FNF:1
FNH:1
DA:3,4
DA:4,4
DA:5,0
LF:3
LH:2
end_of_record
TN:
SF:/work/src/unused.rs
FN:1,_RNvCs_4demo6unused
FNDA:0,_RNvCs_4demo6unused
FNF:1
FNH:0
DA:1,0
DA:2,0
LF:2
LH:0
end_of_record
`
	path := filepath.Join(t.TempDir(), "lcov.info")
	if err := os.WriteFile(path, []byte(sample), 0644); err != nil {
		t.Fatalf("failed to write sample: %v", err)
	}

	data := parseLcov(path, "Rust", "🦀")
	if !data.Available || data.LinesHit != 2 || data.LinesTotal != 5 || data.Pct != 40.0 {
		t.Errorf("expected 2/5 lines (40%%), got %+v", data)
	}
}
