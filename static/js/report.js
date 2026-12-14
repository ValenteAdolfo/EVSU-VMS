document.getElementById('print-btn').addEventListener('click', function () { window.print(); });
window.addEventListener('load', function () { setTimeout(function () { window.print(); }, 300); });
