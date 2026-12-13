(() => {
    const host = document.getElementById('pickup-map');
    if (!window.L) {
        host.textContent = 'Map unavailable. Browse the pickup locations below.';
        return;
    }
    const map = L.map(host, {scrollWheelZoom:false});
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
    }).addTo(map);
    const bounds = [];
    for (const card of document.querySelectorAll('[data-lat][data-lng]')) {
        const point = [Number(card.dataset.lat), Number(card.dataset.lng)];
        const popup = document.createElement('div');
        for (const item of card.children) popup.append(item.cloneNode(true));
        L.circleMarker(point, {radius:9,color:'#163d32',fillColor:'#d6a85f',fillOpacity:1})
            .addTo(map).bindPopup(popup);
        bounds.push(point);
    }
    map.fitBounds(bounds, {maxZoom:14,padding:[24,24]});
})();
