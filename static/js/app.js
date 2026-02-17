// static/js/app.js
function initLegend() {
    const scale = document.querySelector(".legend-scale");
    // RainViewer Universal Blue dBZ color mapping (approximate)
    const levels = [
        { color: "#9bf7f7", label: "Light" },
        { color: "#00e500", label: "" },
        { color: "#00a600", label: "Moderate" },
        { color: "#ffff00", label: "" },
        { color: "#ff8c00", label: "Heavy" },
        { color: "#ff0000", label: "" },
        { color: "#c80000", label: "Extreme" },
        { color: "#ff00ff", label: "" },
        { color: "#9932cc", label: "Hail" },
    ];
    levels.forEach((l) => {
        const row = document.createElement("div");
        row.className = "legend-row";
        row.innerHTML = `<span class="legend-color" style="background:${l.color}"></span><span class="legend-label">${l.label}</span>`;
        scale.appendChild(row);
    });
}

// App initialization
async function init() {
    const map = WeatherMap.init();
    initLegend();
    await Radar.init(map);
    Weather.init(map);
    Alerts.init(map);
}

document.addEventListener("DOMContentLoaded", init);
