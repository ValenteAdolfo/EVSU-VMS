(function () {
  var d = JSON.parse(document.getElementById('chart-data').textContent);
  var grid = { color: '#e2e8f0' };
  new Chart(document.getElementById('dashChart'), {
    type: 'bar',
    data: {
      labels: d.labels,
      datasets: d.datasets.map(function (s) {
        return { label: s.label, data: s.data, backgroundColor: s.color + (d.stacked ? 'bb' : '99'),
                 borderColor: s.color, borderWidth: d.stacked ? 1 : 2, borderRadius: d.stacked ? 2 : 4 };
      })
    },
    options: { responsive: true, maintainAspectRatio: false,
      plugins: { legend: { display: d.stacked, labels: { boxWidth: 12, font: { size: 11 }, padding: 10 } } },
      scales: { x: { stacked: d.stacked, grid: { display: false } },
                y: { stacked: d.stacked, beginAtZero: true, grid: grid, ticks: { precision: 0 } } } }
  });
  new Chart(document.getElementById('co2Chart'), {
    type: 'bar',
    data: { labels: d.labels, datasets: [{ label: 'CO2 (g)', data: d.co2, backgroundColor: '#6366f188',
            borderColor: '#6366f1', borderWidth: 2, borderRadius: 5 }] },
    options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } },
      scales: { x: { grid: { display: false } },
                y: { beginAtZero: true, grid: grid, ticks: { callback: function (v) { return v + 'g'; } } } } }
  });
})();
