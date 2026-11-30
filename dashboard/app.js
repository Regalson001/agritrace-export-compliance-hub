
const $ = id => document.getElementById(id);

let map;
let markers;

async function api(endpoint, options = {}) {

    const response = await fetch(endpoint, {
        headers: {
            "Content-Type": "application/json"
        },
        ...options
    });

    const data = await response.json();

    if (!response.ok) {
        throw new Error(data.error || "Request failed");
    }

    return data;
}

function safe(value) {
    return String(value ?? "").replace(
        /[&<>"']/g,
        char => ({
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#39;"
        })[char]
    );
}

function initializeMap() {

    if (!window.L || map) return;

    map = L.map("map").setView(
        [-0.8, 37.1],
        6
    );

    L.tileLayer(
        "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
        {
            attribution: "&copy; OpenStreetMap contributors"
        }
    ).addTo(map);

    markers = L.featureGroup().addTo(map);
}

function renderMap(lots) {

    initializeMap();

    if (!map) return;

    markers.clearLayers();

    const validLots = lots.filter(
        lot =>
            Number.isFinite(Number(lot.latitude)) &&
            Number.isFinite(Number(lot.longitude)) &&
            lot.latitude !== null &&
            lot.longitude !== null
    );

    validLots.forEach(lot => {

        L.marker([
            lot.latitude,
            lot.longitude
        ])
        .bindPopup(`
            <b>${safe(lot.lot_id)}</b>
            <br>${safe(lot.commodity)}
            <br>${safe(lot.origin)}
        `)
        .addTo(markers);

    });

    if (validLots.length) {
        map.fitBounds(markers.getBounds().pad(.2));
    }
}

function renderDistribution(counts) {

    const labels = [
        "COMPLIANT",
        "REVIEW",
        "NON_COMPLIANT",
        "PENDING"
    ];

    const colors = [
        "#278657",
        "#d6a44f",
        "#c65757",
        "#aeb9b1"
    ];

    const values = labels.map(
        label => counts[label] || 0
    );

    const total = values.reduce(
        (a, b) => a + b,
        0
    );

    let angle = -90;
    let paths = "";

    values.forEach((value, index) => {

        if (!value || !total) return;

        const next = angle + value / total * 360;

        const start = [
            100 + 75 * Math.cos(angle * Math.PI / 180),
            100 + 75 * Math.sin(angle * Math.PI / 180)
        ];

        const end = [
            100 + 75 * Math.cos(next * Math.PI / 180),
            100 + 75 * Math.sin(next * Math.PI / 180)
        ];

        const large = next - angle > 180 ? 1 : 0;

        paths += `
            <path
                d="M100 100 L${start[0]} ${start[1]}
                A75 75 0 ${large} 1 ${end[0]} ${end[1]} Z"
                fill="${colors[index]}"
            />
        `;

        angle = next;
    });

    $("distribution").innerHTML = `
        <svg viewBox="0 0 200 200">
            ${paths}
            <circle cx="100" cy="100" r="47" fill="white"/>
            <text x="100" y="105"
                text-anchor="middle"
                font-size="24"
                font-weight="700"
                fill="#172b27">${total}</text>
        </svg>
    `;

    $("legend").innerHTML = labels.map(
        (label, index) => `
            <span style="color:${colors[index]}">
                ● ${label.replace("_", " ")}: ${values[index]}
            </span>
        `
    ).join("");
}

function renderTrend(lots) {

    const values = lots.map(
        lot => Number(lot.moisture_pct)
    ).filter(Number.isFinite).slice(0, 15).reverse();

    if (!values.length) {
        $("trendChart").textContent = "No readings available.";
        return;
    }

    const min = Math.min(...values) - 1;
    const max = Math.max(...values) + 1;
    const range = max - min || 1;

    const points = values.map((value, index) => {

        const x = 20 + index * (
            560 / Math.max(1, values.length - 1)
        );

        const y = 155 - (
            (value - min) / range * 125
        );

        return `${x},${y}`;
    }).join(" ");

    $("trendChart").innerHTML = `
        <svg viewBox="0 0 600 180"
             preserveAspectRatio="none">
            <line x1="20" y1="155" x2="580" y2="155"
                  stroke="#e6ece8"/>
            <polyline
                points="${points}"
                fill="none"
                stroke="#176b4b"
                stroke-width="3"
                stroke-linejoin="round"
            />
        </svg>
    `;
}

function renderLots(lots) {

    $("lotsTable").innerHTML = lots.map(lot => `

        <tr>
            <td><b>${safe(lot.lot_id)}</b></td>
            <td>${safe(lot.commodity)}</td>
            <td>${safe(lot.origin)}</td>
            <td>${safe(lot.destination)}</td>
            <td>${Number(lot.quantity_kg).toLocaleString()} kg</td>
            <td>${Number(lot.moisture_pct).toFixed(1)}%</td>

            <td>
                <span class="status ${safe(lot.overall_status)}">
                    ${safe(lot.overall_status)}
                </span>
            </td>

            <td>
                <button class="action"
                    data-action="analyze"
                    data-id="${safe(lot.lot_id)}">
                    Analyze
                </button>

                <button class="action"
                    data-action="seal"
                    data-id="${safe(lot.lot_id)}">
                    Seal
                </button>
            </td>
        </tr>

    `).join("") || `
        <tr>
            <td colspan="8">No consignments registered.</td>
        </tr>
    `;
}

async function refreshDashboard() {

    const [metrics, telemetry] = await Promise.all([
        api("/api/metrics"),
        api("/api/telemetry")
    ]);

    $("totalLots").textContent = metrics.total_lots;
    $("compliantLots").textContent = metrics.compliant;
    $("reviewLots").textContent =
        metrics.review + metrics.non_compliant;

    $("sealedLots").textContent = metrics.sealed_lots;

    renderDistribution(metrics.status_distribution);
    renderTrend(metrics.lots);
    renderLots(metrics.lots);
    renderMap(metrics.lots);

    const statuses = telemetry.statuses;

    $("syncStats").innerHTML = [
        ["Pending", statuses.PENDING || 0],
        ["Synced", statuses.SYNCED || 0],
        ["Retries", statuses.RETRY || 0],
        ["Failed", statuses.FAILED || 0]
    ].map(([name, value]) => `
        <div class="sync-item">
            <b>${value}</b>
            <span>${name}</span>
        </div>
    `).join("");
}

async function analyzeLot(id) {

    const result = await api(
        `/api/lots/${encodeURIComponent(id)}/analyze`,
        {method: "POST"}
    );

    alert(
        `Analysis: ${result.overall_status}\n` +
        result.anomaly.summary
    );

    await refreshDashboard();
}

async function sealLot(id) {

    const result = await api(
        `/api/lots/${encodeURIComponent(id)}/seal`,
        {method: "POST"}
    );

    $("payloadInput").value = JSON.stringify(
        result.payload,
        null,
        2
    );

    await refreshDashboard();

    alert("Provenance seal generated.");
}

$("lotsTable").addEventListener("click", async event => {

    const button = event.target.closest("button[data-action]");

    if (!button) return;

    try {
        if (button.dataset.action === "analyze") {
            await analyzeLot(button.dataset.id);
        } else if (button.dataset.action === "seal") {
            await sealLot(button.dataset.id);
        }
    } catch (error) {
        alert(error.message);
    }
});

$("refreshBtn").onclick = refreshDashboard;

$("demoBtn").onclick = async () => {

    try {
        await api("/api/demo", {method: "POST"});
        await refreshDashboard();
        alert("Demo data loaded.");
    } catch (error) {
        alert(error.message);
    }
};

$("processSync").onclick = async () => {

    try {
        const result = await api(
            "/api/sync/process",
            {method: "POST"}
        );

        await refreshDashboard();

        alert(
            `Checked: ${result.checked}\n` +
            `Processed: ${result.processed}`
        );

    } catch (error) {
        alert(error.message);
    }
};

$("verifyBtn").onclick = async () => {

    try {

        const payload = JSON.parse(
            $("payloadInput").value
        );

        const result = await api(
            "/api/verify",
            {
                method: "POST",
                body: JSON.stringify({payload})
            }
        );

        $("verificationResult").textContent =
            JSON.stringify(result, null, 2);

    } catch (error) {

        $("verificationResult").textContent =
            error.message;
    }
};

$("csvExport").onclick = () => {
    window.location.href = "/api/export/manifest.csv";
};

$("jsonExport").onclick = () => {
    window.location.href = "/api/export/manifest.json";
};

refreshDashboard().catch(console.error);
