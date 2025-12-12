(() => {
  const {
    WINDOW_MINUTES,
    TEMP_UNITS,
    MIN_TEMP_F,
    MAX_TEMP_F,
  } = window.THERMO_CONFIG;

  const WINDOW_MS = WINDOW_MINUTES * 60 * 1000;
  const FUTURE_MS = 60 * 60 * 1000; // 1 hour ahead
  const REFRESH_INTERVAL_MS = 10000; // 10 seconds
  const UNITS_LABEL = TEMP_UNITS === "F" ? "°F" : "°C";

  // MIN/MAX for display, TEMP_UNITS-aware
  const MIN_TEMP = TEMP_UNITS === "F"
    ? MIN_TEMP_F
    : (MIN_TEMP_F - 32) * 5 / 9;
  const MAX_TEMP = TEMP_UNITS === "F"
    ? MAX_TEMP_F
    : (MAX_TEMP_F - 32) * 5 / 9;

  const timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone;

  const currentTempEl = document.getElementById('current-temp');
  const timestampEl = document.getElementById('timestamp');
  const ctx = document.getElementById('tempChart').getContext('2d');

  let latestCurrent = null;

  function cToUnits(c) {
    if (TEMP_UNITS === "F") {
      return c * 9 / 5 + 32;
    }
    return c;
  }

  // Parse ISO like "2025-12-11T23:44:05.842038" as UTC, return a Date object
  function parseIsoAsUTC(ts) {
    if (typeof ts !== 'string') return new Date(NaN);
    const m = ts.match(
      /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.(\d+))?$/
    );
    if (!m) return new Date(NaN);

    const year = parseInt(m[1], 10);
    const month = parseInt(m[2], 10); // 1-12
    const day = parseInt(m[3], 10);
    const hour = parseInt(m[4], 10);
    const minute = parseInt(m[5], 10);
    const second = parseInt(m[6], 10);
    let ms = 0;
    if (m[7]) {
      const frac = m[7].slice(0, 3).padEnd(3, '0');
      ms = parseInt(frac, 10);
    }

    return new Date(Date.UTC(year, month - 1, day, hour, minute, second, ms));
  }

  function formatLocalFromUTC(ts) {
    const d = parseIsoAsUTC(ts);
    if (isNaN(d)) return ts;
    const options = {
      year: 'numeric',
      month: 'short',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    };
    return d.toLocaleString(undefined, options);
  }

  // ----------- CHART SETUP -----------
  let tempChart = new Chart(ctx, {
    type: 'line',
    data: {
      datasets: [{
        label: `Temperature (${UNITS_LABEL})`,
        data: [],          // { x: Date, y: valueInUnits }
        borderWidth: 2,
        pointRadius: 0,
        tension: 0.2
      }]
    },
    options: {
      parsing: false,       // we provide {x,y} directly
      responsive: true,
      plugins: {
        legend: {
          display: true
        }
      },
      scales: {
        x: {
          type: 'time',
          time: {
            unit: 'day',
            stepSize: 1
          },
          title: {
            display: true,
            text: `Time (${timeZone})`
          }
        },
        y: {
          min: MIN_TEMP,
          max: MAX_TEMP,
          title: {
            display: true,
            text: `Temperature (${UNITS_LABEL})`
          }
        }
      }
    }
  });

  // ----------- API CALLS -----------

  async function fetchTemps() {
    const resp = await fetch(`/api/temps?window_minutes=${WINDOW_MINUTES}`);
    if (!resp.ok) {
      console.error("Failed to fetch history");
      return [];
    }
    return await resp.json();
  }

  async function fetchCurrentTemp() {
    const resp = await fetch('/api/current_temp');
    if (!resp.ok) {
      console.error("Failed to fetch current temp");
      return null;
    }
    return await resp.json();
  }

  // ----------- DYNAMIC Y-AXIS -----------

  function computeYRange(points) {
    if (!points.length) {
      return { yMin: MIN_TEMP, yMax: MAX_TEMP };
    }

    const tempsOnly = points.map(p => p.y);
    let dataMin = Math.min(...tempsOnly);
    let dataMax = Math.max(...tempsOnly);
    let span = dataMax - dataMin;

    const GLOBAL_MIN = MIN_TEMP;
    const GLOBAL_MAX = MAX_TEMP;
    const MIN_SPAN   = 30;      // minimum visible range (degrees)
    const PAD_FRAC   = 0.10;    // 10% padding

    let yMin, yMax;

    if (span < MIN_SPAN) {
      const center = (dataMin + dataMax) / 2;
      yMin = center - MIN_SPAN / 2;
      yMax = center + MIN_SPAN / 2;
    } else {
      const pad = span * PAD_FRAC;
      yMin = dataMin - pad;
      yMax = dataMax + pad;
    }

    yMin = Math.max(yMin, GLOBAL_MIN);
    yMax = Math.min(yMax, GLOBAL_MAX);

    return { yMin, yMax };
  }

  // ----------- UI UPDATE FUNCTIONS -----------

  async function updateCurrentTemp() {
    const data = await fetchCurrentTemp();
    if (!data) {
      currentTempEl.textContent = `Current temperature: -- ${UNITS_LABEL}`;
      timestampEl.textContent = 'Last reading: unavailable';
      latestCurrent = null;
      return;
    }

    latestCurrent = data;  // { temp_c, timestamp }

    const tempInUnits = cToUnits(data.temp_c);
    currentTempEl.textContent =
      `Current temperature: ${tempInUnits.toFixed(1)} ${UNITS_LABEL}`;
    timestampEl.textContent =
      `Last reading: ${formatLocalFromUTC(data.timestamp)} (${timeZone})`;
  }

  async function updateGraph() {
    const history = await fetchTemps();

    const now = new Date();
    const minX = new Date(now.getTime() - WINDOW_MS);
    const maxX = new Date(now.getTime() + FUTURE_MS);

    const points = [];

    // DB points
    for (const d of history) {
      const x = parseIsoAsUTC(d.timestamp);
      if (isNaN(x.getTime())) continue;
      const y = cToUnits(d.temp_c);
      points.push({ x, y });
    }

    // Also plot the current live reading, if we have one
    if (latestCurrent) {
      const x = parseIsoAsUTC(latestCurrent.timestamp);
      if (!isNaN(x.getTime())) {
        const y = cToUnits(latestCurrent.temp_c);
        points.push({ x, y });
      }
    }

    const { yMin, yMax } = computeYRange(points);

    tempChart.data.datasets[0].data = points;
    tempChart.options.scales.x.min = minX;
    tempChart.options.scales.x.max = maxX;
    tempChart.options.scales.y.min = yMin;
    tempChart.options.scales.y.max = yMax;

    tempChart.update();
  }

  async function updateAll() {
    await updateCurrentTemp();
    await updateGraph();
  }

  // Initial load + periodic refresh
  updateAll();
  setInterval(updateAll, REFRESH_INTERVAL_MS);
})();
