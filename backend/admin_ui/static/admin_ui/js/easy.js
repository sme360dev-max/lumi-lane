/*
   Lists that work the way people expect from everyday apps.

   - A whole row opens its record, not only the name in it.
   - Django's "Action: [--------] Go · 0 of 7 selected" bar is replaced by a
     bar of plain buttons that slides up once something is ticked
     ("2 selected · Confirm · Cancel booking · Delete · Clear").

   Everything here is an extra: without this script the page keeps Django's
   own link and action bar and works the same.
*/
(function () {
    "use strict";

    function ready(fn) {
        if (document.readyState === "loading") {
            document.addEventListener("DOMContentLoaded", fn);
        } else {
            fn();
        }
    }

    var SKIP = ".action-checkbox, a, button, input, select, textarea, label, summary, details, [data-hv-no-row-link]";

    /* Rows that only hold text and one link: click anywhere to open. Rows with
       boxes to type in (prices, page text) are left alone, so a click meant
       for a field never leaves the page. */
    function wireRowLinks() {
        var table = document.getElementById("result_list");
        if (!table) return;
        table.querySelectorAll("tbody tr").forEach(function (row) {
            var editable = row.querySelector("input:not(.action-select), select, textarea");
            var link = row.querySelector("th a[href], td a[href]");
            if (editable || !link) return;
            row.classList.add("hv-row-link");
            row.addEventListener("click", function (event) {
                if (event.target.closest(SKIP)) return;
                if (window.getSelection && String(window.getSelection())) return; // copying text
                if (event.ctrlKey || event.metaKey || event.button === 1) {
                    window.open(link.href, "_blank");
                } else {
                    window.location.href = link.href;
                }
            });
        });
    }

    /* "Mark selected as confirmed" reads better on a button as "Mark as confirmed". */
    function buttonLabel(option) {
        if (option.value === "delete_selected") return "Delete";
        return option.textContent
            .replace(/\s+selected\s+as\s+/i, " as ")
            .replace(/\s+(the\s+)?selected\b/i, "")
            .trim();
    }

    function wireBulkBar() {
        var form = document.getElementById("changelist-form");
        if (!form) return;
        var actions = form.querySelector(".actions");
        var select = actions && actions.querySelector('select[name="action"]');
        var go = actions && actions.querySelector('button[name="index"]');
        if (!select || !go) return;

        // Delete goes last, away from the everyday buttons.
        var options = Array.prototype.filter.call(select.options, function (o) { return o.value; });
        options.sort(function (a, b) {
            return (a.value === "delete_selected") - (b.value === "delete_selected");
        });
        if (!options.length) return;

        var bar = document.createElement("div");
        bar.className = "hv-bulkbar";
        bar.setAttribute("role", "region");
        bar.setAttribute("aria-label", "Selected records");
        bar.hidden = true;

        var count = document.createElement("p");
        count.className = "hv-bulkbar-count";
        count.setAttribute("aria-live", "polite");
        bar.appendChild(count);

        var buttons = document.createElement("div");
        buttons.className = "hv-bulkbar-buttons";
        options.forEach(function (option) {
            var button = document.createElement("button");
            button.type = "button";
            button.className = "hv-bulkbar-btn" + (option.value === "delete_selected" ? " is-danger" : "");
            button.textContent = buttonLabel(option);
            button.title = option.textContent.trim();
            button.addEventListener("click", function () {
                select.value = option.value;
                select.dispatchEvent(new Event("change", { bubbles: true }));
                go.click(); // Django's own checks (unsaved edits) still run.
            });
            buttons.appendChild(button);
        });
        bar.appendChild(buttons);

        var clear = document.createElement("button");
        clear.type = "button";
        clear.className = "hv-bulkbar-clear";
        clear.textContent = "Clear";
        clear.addEventListener("click", function () {
            var all = document.getElementById("action-toggle");
            form.querySelectorAll("input.action-select:checked").forEach(function (box) {
                box.click();
            });
            if (all && all.checked) all.click();
            refresh();
        });
        bar.appendChild(clear);

        form.appendChild(bar);
        form.classList.add("hv-has-bulkbar");

        function refresh() {
            var ticked = form.querySelectorAll("input.action-select:checked").length;
            var across = form.querySelector('input[name="select_across"]');
            var total = form.querySelectorAll("input.action-select").length;
            var all = across && across.value === "1";
            bar.hidden = ticked === 0;
            count.textContent = all ? "All selected" : ticked + " of " + total + " selected";
            document.body.classList.toggle("hv-bulk-open", ticked > 0);
        }

        form.addEventListener("change", function (event) {
            if (event.target.matches("input.action-select, #action-toggle")) {
                // Django updates the boxes in the same tick; read them after.
                window.setTimeout(refresh, 0);
            }
        });
        form.addEventListener("click", function (event) {
            if (event.target.closest(".actions a")) window.setTimeout(refresh, 0);
        });
        window.addEventListener("pageshow", refresh);
        refresh();
    }

    ready(function () {
        wireRowLinks();
        wireBulkBar();
    });
})();
