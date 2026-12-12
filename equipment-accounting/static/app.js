// Подтверждение удаления: формы с атрибутом data-confirm
// спрашивают пользователя перед отправкой (требование ТЗ, этап 4).
document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("form[data-confirm]").forEach(function (form) {
        form.addEventListener("submit", function (event) {
            if (!window.confirm(form.dataset.confirm)) {
                event.preventDefault();
            }
        });
    });

    // Если владелец не выбран — статус принудительно «На складе»
    // (зеркалит серверное правило, чтобы пользователь видел это сразу).
    var ownerSelect = document.getElementById("employee_id");
    var statusSelect = document.getElementById("status");
    if (ownerSelect && statusSelect) {
        function syncStatus() {
            if (!ownerSelect.value) {
                statusSelect.value = "На складе";
            }
        }
        ownerSelect.addEventListener("change", function () {
            if (ownerSelect.value && statusSelect.value === "На складе") {
                statusSelect.value = "В работе";
            } else {
                syncStatus();
            }
        });
        statusSelect.addEventListener("change", function () {
            if (statusSelect.value === "На складе") ownerSelect.value = "";
        });
        syncStatus();
    }
});
