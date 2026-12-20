document.querySelectorAll('table.sortable').forEach(function (table) {
  var heads = table.querySelectorAll('th');
  heads.forEach(function (th, col) {
    var btn = th.querySelector('button');
    if (!btn) return;
    btn.addEventListener('click', function () {
      var asc = th.getAttribute('aria-sort') !== 'ascending';
      heads.forEach(function (h) { h.removeAttribute('aria-sort'); });
      th.setAttribute('aria-sort', asc ? 'ascending' : 'descending');
      var numeric = th.dataset.type === 'num';
      var body = table.tBodies[0];
      var rows = Array.prototype.slice.call(body.rows);
      rows.sort(function (a, b) {
        var x = a.cells[col].dataset.v, y = b.cells[col].dataset.v;
        var r = numeric ? parseFloat(x) - parseFloat(y) : x.localeCompare(y, 'fr');
        return asc ? r : -r;
      });
      rows.forEach(function (r) { body.appendChild(r); });
    });
  });
});
// Sur petit écran, la carte est limitée par la largeur : on réduit sa hauteur pour éviter le vide.
if (window.matchMedia('(max-width: 860px)').matches && window.Plotly) {
  document.querySelectorAll('.map-frame .plotly-graph-div').forEach(function (div) {
    div.style.height = '380px';
    if (div.parentElement) div.parentElement.style.height = '380px';
    window.Plotly.relayout(div, {height: 380});
  });
}
// Tableaux : un clic les rend défilables, la sortie de la souris les bloque à nouveau.
document.querySelectorAll('.scroll').forEach(function (box) {
  box.addEventListener('click', function () { box.classList.add('actif'); });
  box.addEventListener('mouseleave', function () { box.classList.remove('actif'); });
});
document.querySelectorAll('input[data-filter]').forEach(function (input) {
  var table = document.getElementById(input.dataset.filter);
  var count = document.getElementById(input.dataset.filter + '-count');
  input.addEventListener('input', function () {
    var q = input.value.trim().toLocaleLowerCase('fr').normalize('NFD').replace(/[\u0300-\u036f]/g, '');
    var shown = 0;
    Array.prototype.forEach.call(table.tBodies[0].rows, function (row) {
      var name = row.cells[0].dataset.v.toLocaleLowerCase('fr').normalize('NFD').replace(/[\u0300-\u036f]/g, '');
      var ok = name.indexOf(q) !== -1;
      row.hidden = !ok; if (ok) shown++;
    });
    if (count) count.textContent = shown + ' zone(s) affichée(s)';
  });
});
