// The same work as ../../jsonschema_bench.bx, with santhosh-tekuri/jsonschema v6:
// go test -bench . -benchmem
package fleetbench

import (
	"os"
	"strings"
	"testing"

	"github.com/santhosh-tekuri/jsonschema/v6"
)

func read(b *testing.B, path string) any {
	f, err := os.Open(path)
	if err != nil {
		b.Fatal(err)
	}
	defer f.Close()
	v, err := jsonschema.UnmarshalJSON(f)
	if err != nil {
		b.Fatal(err)
	}
	return v
}

func compile(b *testing.B, root string) *jsonschema.Schema {
	c := jsonschema.NewCompiler()
	if err := c.AddResource("https://fleet.example/schemas/fleet.json", read(b, "../profile.schema.json")); err != nil {
		b.Fatal(err)
	}
	if err := c.AddResource("https://fleet.example/schemas/profile.json", read(b, "../profile_only.schema.json")); err != nil {
		b.Fatal(err)
	}
	s, err := c.Compile(root)
	if err != nil {
		b.Fatal(err)
	}
	return s
}

func BenchmarkCompile(b *testing.B) {
	for i := 0; i < b.N; i++ {
		compile(b, "https://fleet.example/schemas/fleet.json")
	}
}

func BenchmarkValidProfile(b *testing.B) {
	s := compile(b, "https://fleet.example/schemas/profile.json")
	v := read(b, "../profile.json")
	b.ResetTimer()
	for i := 0; i < b.N; i++ {
		if err := s.Validate(v); err != nil {
			b.Fatal(err)
		}
	}
}

func BenchmarkInvalidProfileErrors(b *testing.B) {
	s := compile(b, "https://fleet.example/schemas/profile.json")
	v := read(b, "../profile_bad.json")
	b.ResetTimer()
	for i := 0; i < b.N; i++ {
		err := s.Validate(v)
		if err == nil || !strings.Contains(err.Error(), "Toronto") && len(err.(*jsonschema.ValidationError).BasicOutput().Errors) == 0 {
			b.Fatal("valid")
		}
		_ = err.(*jsonschema.ValidationError).BasicOutput()
	}
}

func BenchmarkFleet(b *testing.B) {
	s := compile(b, "https://fleet.example/schemas/fleet.json")
	v := read(b, "../fleet.json")
	b.ResetTimer()
	for i := 0; i < b.N; i++ {
		if err := s.Validate(v); err != nil {
			b.Fatal(err)
		}
	}
}
