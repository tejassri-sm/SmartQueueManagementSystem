/**
 * Student portal interactions and service filtering
 */
document.addEventListener("DOMContentLoaded", () => {
    // Service Search Filter on student services page
    const serviceSearchInput = document.getElementById("service-search-input");
    if (serviceSearchInput) {
        serviceSearchInput.addEventListener("input", (e) => {
            const query = e.target.value.toLowerCase().trim();
            const cards = document.querySelectorAll(".service-catalog-item");
            cards.forEach((card) => {
                const name = card.dataset.serviceName ? card.dataset.serviceName.toLowerCase() : "";
                const code = card.dataset.serviceCode ? card.dataset.serviceCode.toLowerCase() : "";
                const desc = card.dataset.serviceDesc ? card.dataset.serviceDesc.toLowerCase() : "";

                if (name.includes(query) || code.includes(query) || desc.includes(query)) {
                    card.style.display = "";
                } else {
                    card.style.display = "none";
                }
            });
        });
    }

    // Cancellation confirmation button
    const confirmCancelBtn = document.getElementById("confirm-cancel-token-btn");
    if (confirmCancelBtn) {
        confirmCancelBtn.addEventListener("click", () => {
            const cancelForm = document.getElementById("cancel-token-form");
            if (cancelForm) cancelForm.submit();
        });
    }
});
