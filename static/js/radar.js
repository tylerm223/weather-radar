// static/js/radar.js
const Radar = {
    frames: [],        // Array of {time, path, type: "past"|"nowcast", layer}
    currentIndex: 0,
    playing: false,
    interval: null,
    speed: 500,        // ms between frames

    async init(map) {
        this.map = map;
        this.timeline = document.getElementById("timeline");
        this.frameTime = document.getElementById("frame-time");
        this.btnPlay = document.getElementById("btn-play");
        this.btnPrev = document.getElementById("btn-prev");
        this.btnNext = document.getElementById("btn-next");
        this.speedSelect = document.getElementById("speed-select");
        this.statusDot = document.querySelector(".status-dot");
        this.statusText = document.querySelector(".status-text");

        this.btnPlay.addEventListener("click", () => this.togglePlay());
        this.btnPrev.addEventListener("click", () => this.prevFrame());
        this.btnNext.addEventListener("click", () => this.nextFrame());
        this.speedSelect.addEventListener("change", (e) => {
            this.speed = parseInt(e.target.value);
            if (this.playing) { this.stop(); this.play(); }
        });
        this.timeline.addEventListener("input", (e) => {
            this.showFrame(parseInt(e.target.value));
        });

        await this.loadFrames();
        this.startAutoRefresh();
    },

    async loadFrames() {
        try {
            const resp = await fetch("/api/radar/frames");
            if (!resp.ok) throw new Error("Failed to load frames");
            const data = await resp.json();

            // Remove old layers
            this.frames.forEach((f) => {
                if (f.layer) this.map.removeLayer(f.layer);
            });

            this.frames = [];
            const allFrames = [
                ...data.past.map((f) => ({ ...f, type: "past" })),
                ...data.nowcast.map((f) => ({ ...f, type: "nowcast" })),
            ];

            allFrames.forEach((f) => {
                const layer = L.tileLayer(
                    `/api/radar/tile/{z}/{x}/{y}/${f.time}`,
                    { opacity: 0, maxZoom: 7, tileSize: 256 }
                );
                layer.addTo(this.map);
                this.frames.push({ ...f, layer });
            });

            this.timeline.max = this.frames.length - 1;
            if (this.frames.length > 0) {
                this.showFrame(this.frames.length - 1); // Show latest
            }

            this.setStatus("connected");
        } catch (e) {
            console.error("Radar load error:", e);
            this.setStatus("error");
        }
    },

    showFrame(index) {
        if (index < 0 || index >= this.frames.length) return;
        // Hide current
        if (this.frames[this.currentIndex]?.layer) {
            this.frames[this.currentIndex].layer.setOpacity(0);
        }
        // Show new
        this.currentIndex = index;
        this.frames[index].layer.setOpacity(0.6);
        this.timeline.value = index;

        // Update timestamp display
        const date = new Date(this.frames[index].time * 1000);
        const timeStr = date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
        const label = this.frames[index].type === "nowcast" ? " (forecast)" : "";
        this.frameTime.textContent = timeStr + label;

        // Color the timeline thumb area
        this.updateTimelineColors();
    },

    updateTimelineColors() {
        const pastCount = this.frames.filter((f) => f.type === "past").length;
        const total = this.frames.length;
        const pastPct = (pastCount / total) * 100;
        this.timeline.style.background = `linear-gradient(to right, #4a9eff 0%, #4a9eff ${pastPct}%, #ff8c00 ${pastPct}%, #ff8c00 100%)`;
    },

    play() {
        this.playing = true;
        this.btnPlay.textContent = "\u23F8"; // pause icon
        this.interval = setInterval(() => {
            let next = this.currentIndex + 1;
            if (next >= this.frames.length) next = 0;
            this.showFrame(next);
        }, this.speed);
    },

    stop() {
        this.playing = false;
        this.btnPlay.textContent = "\u25B6"; // play icon
        if (this.interval) {
            clearInterval(this.interval);
            this.interval = null;
        }
    },

    togglePlay() {
        this.playing ? this.stop() : this.play();
    },

    nextFrame() {
        this.stop();
        const next = Math.min(this.currentIndex + 1, this.frames.length - 1);
        this.showFrame(next);
    },

    prevFrame() {
        this.stop();
        const prev = Math.max(this.currentIndex - 1, 0);
        this.showFrame(prev);
    },

    setStatus(status) {
        this.statusDot.className = "status-dot " + status;
        this.statusText.textContent =
            status === "connected" ? "Live" :
            status === "error" ? "Radar unavailable" : "Connecting...";
    },

    startAutoRefresh() {
        setInterval(() => this.loadFrames(), 120000); // Every 2 minutes
    },
};
