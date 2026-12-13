const test = require("node:test")
const assert = require("node:assert/strict")
const {match, sources, topics} = require("../../build/h3/search/assistance.js")
const guide = require("../src/guide.json")

test("the local matcher offers existing topics only", () => {
  assert.equal(match("What if a finger is cut off?"), "part")
  assert.equal(match("How can I stop heavy bleeding?"), "bleeding")
  assert.equal(match("what do I tell the dispatcher"), "dispatch")
  assert.equal(match("unresponsive not breathing"), "breathing")
  assert.equal(match(""), null)
  assert.equal(match("diagnose a fracture and prescribe medication"), null)
})

test("every prompt has references and a bounded local response", () => {
  assert.equal(topics.length, 6)
  for (const topic of topics) {
    const step = guide[topic]
    assert.ok(step.text.length > 0 && step.text.length <= 600)
    assert.ok(step.refs.length >= 2)
    for (const id of step.refs) assert.match(sources[id][1], /^https:\/\//)
  }
  assert.ok(guide.bleeding.refs.includes("who"))
  assert.ok(guide.part.refs.includes("part"))
  assert.match(guide.safety.text, /106/)
})
