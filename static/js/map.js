const WeatherMap = {
    map: null,
    defaultLat: 39.8,
    defaultLon: -98.6,
    defaultZoom: 5,

    init() {
        this.map = L.map("map", {
            center: [this.defaultLat, this.defaultLon],
            zoom: this.defaultZoom,
            zoomControl: true,
        });

        L.tileLayer(
            "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png",
            {
                attribution: '&copy; <a href="https://carto.com/">CARTO</a>',
                subdomains: "abcd",
                maxZoom: 19,
            }
        ).addTo(this.map);

        if (navigator.geolocation) {
            navigator.geolocation.getCurrentPosition(
                (pos) => {
                    this.map.setView(
                        [pos.coords.latitude, pos.coords.longitude],
                        8
                    );
                },
                () => {}
            );
        }

        return this.map;
    },
};
