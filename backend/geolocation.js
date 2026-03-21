function getLocation() {
    const status = document.getElementById('location-status');
    const latInput = document.getElementById('latitude');
    const lonInput = document.getElementById('longitude');

    status.textContent = 'Fetching location...';

    if (navigator.geolocation) {
        navigator.geolocation.getCurrentPosition(
            (position) => {
                const latitude = position.coords.latitude;
                const longitude = position.coords.longitude;

                latInput.value = latitude;
                lonInput.value = longitude;

                status.textContent = `✅ Location captured: Lat: ${latitude.toFixed(4)}, Lon: ${longitude.toFixed(4)}`;
                status.classList.remove('text-gray-500', 'text-red-500');
                status.classList.add('text-green-600');
            },
            (error) => {
                status.textContent = `Error: ${error.message}. Please ensure location services are enabled.`;
                status.classList.remove('text-gray-500', 'text-green-600');
                status.classList.add('text-red-500');
            }
        );
    } else {
        status.textContent = "Geolocation is not supported by this browser.";
        status.classList.add('text-red-500');
    }
}