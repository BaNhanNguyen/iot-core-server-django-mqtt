document.addEventListener("DOMContentLoaded", function () {
  const ctx = document.getElementById("sensorChart").getContext("2d");

  new Chart(ctx, {
    type: "line",
    data: {
      labels: chartLabels, // Đọc từ biến global khởi tạo bên HTML
      datasets: [
        {
          label: "Nhiệt độ (°C)",
          data: tempData,
          borderColor: "rgb(255, 99, 132)",
          tension: 0.1,
        },
        {
          label: "Độ ẩm (%)",
          data: humData,
          borderColor: "rgb(54, 162, 235)",
          tension: 0.1,
        },
      ],
    },
    options: {
      responsive: true,
      scales: { y: { beginAtZero: true } },
    },
  });
});
