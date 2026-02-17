// static/js/alerts.js
const Alerts = {
    banner: null,

    init(map) {
        this.map = map;
        this.banner = document.getElementById("alert-banner");

        // Fetch alerts for map center
        this.checkAlerts();
        map.on("moveend", () => this.checkAlerts());
    },

    async checkAlerts() {
        const center = this.map.getCenter();
        try {
            const resp = await fetch(
                `/api/alerts/${center.lat.toFixed(4)}/${center.lng.toFixed(4)}`
            );
            if (!resp.ok) throw new Error("Alerts unavailable");
            const alerts = await resp.json();
            this.render(alerts);
        } catch (e) {
            // Silently fail — alerts are supplementary
            this.banner.classList.add("hidden");
        }
    },

    render(alerts) {
        if (!alerts || alerts.length === 0) {
            this.banner.classList.add("hidden");
            return;
        }

        const severityClass = {
            Extreme: "severity-extreme",
            Severe: "severity-severe",
            Moderate: "severity-moderate",
            Minor: "severity-minor",
        };

        const html = alerts.map((a) => {
            const cls = severityClass[a.severity] || "severity-minor";
            return `<div class="alert-item ${cls}" onclick="this.querySelector('.alert-details').classList.toggle('hidden')">
                <strong>${a.event}</strong> — ${a.headline || ""}
                <div class="alert-details hidden">
                    <p>${a.description || ""}</p>
                    ${a.instruction ? `<p><strong>Action:</strong> ${a.instruction}</p>` : ""}
                </div>
            </div>`;
        }).join("");

        this.banner.innerHTML = html;
        this.banner.classList.remove("hidden");
    },
};
