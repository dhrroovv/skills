# Probe snippets

Replace `<id>` with the session id and `<LOG>` with the absolute log path from `debugctl start`. Keep the marker comments exactly as shown; cleanup depends on them. Wrap probes so a failure in logging cannot change behavior.

## Python

```python
# DEBUG-PROBE[<id>] BEGIN
try:
    import json as _j, time as _t

    with open("<LOG>", "a") as _f:
        _f.write(
            _j.dumps(
                {
                    "hypothesis": "H1",
                    "label": "before_charge",
                    "ts": _t.time(),
                    "data": {"amount": amount, "user": type(user).__name__},
                },
                default=str,
            )
            + "\n"
        )
except Exception:
    pass
# DEBUG-PROBE[<id>] END
```

## JavaScript / TypeScript (Node)

```js
// DEBUG-PROBE[<id>] BEGIN
try {
  require("fs").appendFileSync(
    "<LOG>",
    JSON.stringify({
      hypothesis: "H1",
      label: "before_save",
      ts: Date.now() / 1000,
      data: { id: item.id, n: items.length },
    }) + "\n",
  );
} catch {}
// DEBUG-PROBE[<id>] END
```

## Browser (needs the collector)

```js
// DEBUG-PROBE[<id>] BEGIN
try {
  fetch("http://127.0.0.1:7777/log", {
    method: "POST",
    mode: "no-cors",
    headers: { "Content-Type": "text/plain" },
    body: JSON.stringify({
      hypothesis: "H2",
      label: "on_render",
      data: { count: items.length },
    }),
  }).catch(() => {});
} catch {}
// DEBUG-PROBE[<id>] END
```

`text/plain` with `no-cors` avoids a CORS preflight. Pages served over https may block calls to `http://127.0.0.1`; if so, use the browser tools to read the console instead and log with `console.log("DEBUG H2", ...)` inside the same markers.

## Go

```go
// DEBUG-PROBE[<id>] BEGIN
if f, err := os.OpenFile("<LOG>", os.O_APPEND|os.O_WRONLY|os.O_CREATE, 0o644); err == nil {
	b, _ := json.Marshal(map[string]any{"hypothesis": "H1", "label": "after_lock", "ts": float64(time.Now().UnixNano()) / 1e9, "data": map[string]any{"n": len(queue)}})
	f.Write(append(b, '\n'))
	f.Close()
}
// DEBUG-PROBE[<id>] END
```

## Shell

```sh
printf '{"hypothesis":"H1","label":"after_build","data":{"rc":%s}}\n' "$?" >> "<LOG>" # DEBUG-PROBE[<id>] LINE
```

## Any other language

Append one JSON object per line to `<LOG>`, or POST it to the collector, inside the same BEGIN/END markers written as that language's comments. If the language has no file API handy, print to stderr with the prefix `DEBUG H1 ...` inside the markers and read it from the process output.
