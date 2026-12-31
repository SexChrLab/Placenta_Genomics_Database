// The two indexes and their record navigators share inclusive year bounds.
const AtlasYears = (() => {
    const year = value => /^[1-9][0-9]{3}$/.test(value) ? Number(value) : null;

    function normalize([start, end], first, last) {
        const clamp = value => Math.max(first, Math.min(last, value));
        const left = clamp(year(start) ?? first);
        const right = clamp(year(end) ?? last);
        const low = Math.min(left, right), high = Math.max(left, right);
        return [low === first ? null : low, high === last ? null : high];
    }

    function read(params, first = 2001, last = 2026) {
        const bounds = [year(params.get("from_year")), year(params.get("to_year"))];
        const legacy = !bounds.some(Boolean) && params.get("period") === "paper";
        return normalize(legacy ? [2002, 2025] : bounds, first, last);
    }

    function write(params, [start, end]) {
        params.delete("period");
        for (const [key, bound] of [["from_year", start], ["to_year", end]]) {
            if (year(bound)) params.set(key, bound);
            else params.delete(key);
        }
        return params;
    }

    function matches(value, [start, end]) {
        if (start == null && end == null) return true;
        const n = year(value);
        return n !== null && (start == null || n >= start) && (end == null || n <= end);
    }

    function setup(onChange = () => {}) {
        const panel = document.getElementById("year-filter");
        const first = Number(panel.dataset.first), last = Number(panel.dataset.last);
        const slider = panel.querySelector(".year-slider");
        const track = slider.querySelector(".year-track");
        const thumbs = [...slider.querySelectorAll("input")];
        const fields = [...panel.querySelectorAll("select")];
        let low, high, committed, drag;

        function paint(left, right) {
            low = left;
            high = right;
            thumbs[0].max = high;
            thumbs[1].min = low;
            thumbs[0].value = fields[0].value = low;
            thumbs[1].value = fields[1].value = high;
            const span = last - first || 1;
            slider.style.setProperty("--from", (low - first) / span);
            slider.style.setProperty("--to", (high - first) / span);
        }

        function get() {
            return [low === first ? null : low, high === last ? null : high];
        }

        function set(bounds) {
            drag = null;
            const [start, end] = normalize(bounds, first, last);
            paint(start ?? first, end ?? last);
            if (start || end) panel.open = true;
            committed = [low, high];
        }

        function commit() {
            if (low === committed[0] && high === committed[1]) return;
            committed = [low, high];
            onChange(get());
        }

        // A select can move the window past its old limits in either direction.
        // Native range inputs are bounded by the other thumb, including for keys.
        function sync(event) {
            const control = event.target;
            const value = Number(control.value);
            if (control === thumbs[0] || control === fields[0]) paint(value, Math.max(value, high));
            else paint(Math.min(value, low), value);
        }
        panel.addEventListener("input", sync);
        panel.addEventListener("change", event => {
            event.stopPropagation();
            sync(event);
            commit();
        });

        // The whole strip is a touch target. Direction resolves which thumb to
        // drag when both are on the same year. Commit once when released.
        function move(event) {
            if (!drag || event.pointerId !== drag.id) return;
            const position = (event.clientX - drag.left) / drag.width;
            const value = Math.round(first + Math.max(0, Math.min(1, position)) * (last - first));
            if (drag.index == null) {
                if (low === high && value === low) return;
                drag.index = value <= (low + high) / 2 ? 0 : 1;
                thumbs[drag.index].focus({preventScroll: true});
            }
            if (drag.index === 0) paint(Math.min(high, value), high);
            else paint(low, Math.max(low, value));
        }
        slider.addEventListener("pointerdown", event => {
            if (event.button !== 0 || drag) return;
            event.preventDefault();
            slider.setPointerCapture(event.pointerId);
            const {left, width} = track.getBoundingClientRect();
            drag = {id: event.pointerId, left, width};
            move(event);
        });
        slider.addEventListener("pointermove", move);
        slider.addEventListener("pointerup", event => {
            if (!drag || event.pointerId !== drag.id) return;
            drag = null;
            commit();
        });
        slider.addEventListener("lostpointercapture", event => {
            if (drag && event.pointerId === drag.id) {
                drag = null;
                paint(...committed);
            }
        });
        set(fields.map(field => field.value));
        slider.hidden = first >= last;
        return {get, set};
    }

    return {read, write, matches, setup};
})();
