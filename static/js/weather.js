// static/js/weather.js
const Weather = {
    panel: null,
    marker: null,

    init(map) {
        this.map = map;
        this.panel = document.getElementById("weather-panel");
        this.currentDiv = document.getElementById("weather-current");
        this.forecastDiv = document.getElementById("weather-forecast");
        document.getElementById("weather-close").addEventListener("click", () => this.close());

        map.on("click", (e) => this.onMapClick(e.latlng));
    },

    async onMapClick(latlng) {
        const { lat, lng } = latlng;

        // Place/move marker
        if (this.marker) this.map.removeLayer(this.marker);
        this.marker = L.circleMarker([lat, lng], {
            radius: 6, color: "#fff", fillColor: "#4a9eff",
            fillOpacity: 1, weight: 2,
        }).addTo(this.map);

        this.panel.classList.remove("hidden");
        this.currentDiv.innerHTML = "<p>Loading...</p>";
        this.forecastDiv.innerHTML = "";

        try {
            const resp = await fetch(`/api/weather/${lat.toFixed(4)}/${lng.toFixed(4)}`);
            if (!resp.ok) throw new Error("Weather unavailable");
            const data = await resp.json();
            this.renderCurrent(data.current);
            this.renderForecast(data.hourly);
        } catch (e) {
            this.currentDiv.innerHTML = "<p>Weather data unavailable</p>";
        }
    },

    renderCurrent(current) {
        this.currentDiv.innerHTML = `
            <div class="weather-grid">
                <div class="weather-stat">
                    <span class="stat-value">${Math.round(current.temperature_2m)}&deg;F</span>
                    <span class="stat-label">Temperature</span>
                </div>
                <div class="weather-stat">
                    <span class="stat-value">${current.relative_humidity_2m}%</span>
                    <span class="stat-label">Humidity</span>
                </div>
                <div class="weather-stat">
                    <span class="stat-value">${Math.round(current.wind_speed_10m)} mph</span>
                    <span class="stat-label">Wind</span>
                </div>
            </div>
        `;
    },

    renderForecast(hourly) {
        const bars = hourly.precipitation_probability.slice(0, 12).map((prob, i) => {
            const time = new Date(hourly.time[i]);
            const hour = time.toLocaleTimeString([], { hour: "numeric" });
            const height = Math.max(prob, 2); // min bar height for visibility
            return `<div class="forecast-bar">
                <div class="bar" style="height:${height}%" title="${prob}%"></div>
                <span class="bar-label">${hour}</span>
            </div>`;
        }).join("");

        this.forecastDiv.innerHTML = `
            <h4>Precipitation Probability</h4>
            <div class="forecast-chart">${bars}</div>
        `;
    },

    close() {
        this.panel.classList.add("hidden");
        if (this.marker) {
            this.map.removeLayer(this.marker);
            this.marker = null;
        }
    },
};
