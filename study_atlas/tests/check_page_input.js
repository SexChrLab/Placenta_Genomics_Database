// Run with node tests/check_page_input.js from the project root.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const source = fs.readFileSync(path.join(__dirname, "../static/atlas.js"), "utf8");

class Control extends EventTarget {
    set value(text) { this.contents = String(text); }
    get value() { return this.contents; }
    focus() { document.activeElement = this; }
    select() {}
    setAttribute(key, value) { this[key] = String(value); }
    setCustomValidity(error) { this.validationMessage = error; }
    reportValidity() { this.reported = this.validationMessage; return !this.validationMessage; }
    emit(type, properties = {}) {
        const event = Object.assign(new Event(type, {cancelable: true}), properties);
        this.dispatchEvent(event);
        return event;
    }
}
const field = new Control(), go = new Control(), total = new Control();
field.parentElement = Object.assign(new Control(), {querySelector: () => go});
field.nextElementSibling = total;
const document = {
    getElementById: id => id === "jumpPage" ? field : null,
    querySelector: sel => sel === "#jumpPage" ? field : null,
};
const pageInput = new Function("document", source + "\nreturn pageInput;")(document);
const jumps = [];
const update = pageInput(target => jumps.push(target));
const edit = text => { field.value = text; field.emit("input"); };
const key = key => field.emit("keydown", {key});

update(18, 63);
assert.equal(String(field.value), "18");
assert.equal(String(total.textContent), "63");
assert.equal(field.parentElement.hidden, false);
field.focus();
edit("6");
edit("63");
assert.deepEqual(jumps, [], "wait for confirmation before changing the page");
assert.ok(key("Enter").defaultPrevented, "Enter must not submit the search form");
assert.deepEqual(jumps, [63]);

update(63, 63);
edit("18");
key("Escape");
assert.equal(String(field.value), "63");
assert.deepEqual(jumps, [63]);
edit("1");
go.emit("click");
assert.deepEqual(jumps, [63, 1]);

update(1, 63);
for (const bad of ["", "0", "-1", "64", "1.5", "2e1", "3x"]) {
    edit(bad);
    field.reported = "";
    key("Enter");
    assert.deepEqual(jumps, [63, 1], "invalid page: " + JSON.stringify(bad));
    assert.match(field.reported, /1.*63/);
    assert.equal(field.validationMessage, "", "must leave the search form usable");
}
edit("44");
update(1, 3);
assert.equal(String(field.value), "1");
assert.equal(String(total.textContent), "3");
edit("4");
go.emit("click");
assert.deepEqual(jumps, [63, 1], "new upper bound must apply to Go");
assert.match(field.reported, /1.*3\./);
edit("3");
key("Enter");
assert.deepEqual(jumps, [63, 1, 3], "recover after invalid entry");
update(1, 1);
assert.equal(field.parentElement.hidden, true);
console.log("Page input passed typing, Enter, Go, Escape, validation and changed result counts.");
