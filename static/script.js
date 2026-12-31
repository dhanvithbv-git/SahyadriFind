
const API = "/api/items";

// Open the report form
function openForm(type) {
    document.getElementById("itemType").value = type;

    document.getElementById("formTitle").textContent =
        `Report ${type} Item`;

    document.getElementById("formModal").style.display = "flex";
}

// Close the report form
function closeForm() {
    document.getElementById("formModal").style.display = "none";

    document.getElementById("reportForm").reset();
}

// Submit a new Lost or Found report with optional photo
document.getElementById("reportForm").addEventListener("submit", async function(e) {
    e.preventDefault();

    const data = new FormData();

    data.append(
        "item_name",
        document.getElementById("itemName").value
    );

    data.append(
        "item_type",
        document.getElementById("itemType").value
    );

    data.append(
        "category",
        document.getElementById("itemCategory").value
    );

    data.append(
        "location",
        document.getElementById("location").value
    );

    data.append(
        "description",
        document.getElementById("description").value
    );

    data.append(
        "contact",
        document.getElementById("contact").value
    );

    // Add optional photo
    const photo = document.getElementById("photo").files[0];

    if (photo) {

        const allowedTypes = [
            "image/jpeg",
            "image/png",
            "image/webp"
        ];

        if (!allowedTypes.includes(photo.type)) {
            alert("Please upload a JPG, PNG or WEBP image.");
            return;
        }

        if (photo.size > 5 * 1024 * 1024) {
            alert("Photo size must be less than 5 MB.");
            return;
        }

        data.append("photo", photo);
    }

    try {
        const response = await fetch(API, {
            method: "POST",
            body: data
        });

        const result = await response.json();

        if (!response.ok) {
            alert(result.error || "Unable to submit report.");
            return;
        }

        alert(result.message);

        closeForm();

        await loadItems();
        await loadStats();

    } catch (error) {
        console.error("Submission error:", error);

        alert("Server connection failed. Please try again.");
    }
});


// Load and display reports
async function loadItems() {

    const search = document.getElementById("search").value;

    const type = document.getElementById("type").value;

    const category = document.getElementById("category").value;

    const params = new URLSearchParams({
        search: search,
        type: type,
        category: category
    });

    try {

        const response = await fetch(`${API}?${params}`);

        if (!response.ok) {
            throw new Error("Unable to retrieve reports.");
        }

        const items = await response.json();

        const container = document.getElementById("items");

        container.innerHTML = "";

        if (items.length === 0) {

            container.innerHTML = "<p>No reports found.</p>";

            return;
        }

        items.forEach(item => {

            const card = document.createElement("div");

            card.className = "item-card";

            // Display uploaded photo
        if (item.image_url) {
            const image = document.createElement("img");
            image.src = item.image_url;
            image.alt = item.item_name;
            image.className = "item-photo";
            image.loading = "lazy";

    // Open the full-size photo when clicked
            image.onclick = () => {
                window.open(item.image_url, "_blank");
            };

            card.appendChild(image);
        }

            // Lost or Found status
            const badge = document.createElement("span");

            badge.className =
                "status " +
                (item.item_type === "Lost" ? "lost" : "");

            badge.textContent =
                item.item_type + " • " + item.status;

            // Item name
            const heading = document.createElement("h3");

            heading.textContent = item.item_name;

            // Category
            const categoryText = document.createElement("p");

            categoryText.textContent =
                "Category: " + item.category;

            // Location
            const locationText = document.createElement("p");

            locationText.textContent =
                "Location: " + item.location;

            // Description
            const description = document.createElement("p");

            description.textContent = item.description;

            // Contact button
            const contact = document.createElement("a");

            contact.textContent = "Contact Reporter";

            contact.href = "tel:" + item.contact;

            contact.className = "contact-link";

            card.append(
                badge,
                heading,
                categoryText,
                locationText,
                description,
                contact
            );

            // Mark as Returned button
            if (item.status === "Open") {

                const returnedButton = document.createElement("button");

                returnedButton.textContent = "Mark as Returned";

                returnedButton.onclick = () => markReturned(item.id);

                card.appendChild(returnedButton);
            }

            container.appendChild(card);

        });

    } catch (error) {

        console.error("Loading reports error:", error);

        document.getElementById("items").textContent =
            "Unable to load reports. Please refresh the page.";
    }
}


// Load dashboard statistics
async function loadStats() {

    try {

        const response = await fetch("/api/stats");

        if (!response.ok) {
            throw new Error("Unable to load statistics.");
        }

        const stats = await response.json();

        document.getElementById("total").textContent =
            stats.total;

        document.getElementById("lost").textContent =
            stats.lost;

        document.getElementById("found").textContent =
            stats.found;

        document.getElementById("returned").textContent =
            stats.returned;

    } catch (error) {

        console.error("Could not load statistics:", error);
    }
}


// Mark an item as returned
async function markReturned(id) {

    const confirmed = confirm(
        "Mark this item as returned?"
    );

    if (!confirmed) return;

    try {

        const response = await fetch(
            `${API}/${id}/return`,
            {
                method: "PATCH"
            }
        );

        const result = await response.json();

        if (!response.ok) {

            alert(result.error || "Unable to update item.");

            return;
        }

        alert(result.message);

        await loadItems();

        await loadStats();

    } catch (error) {

        console.error("Update error:", error);

        alert("Server connection failed.");
    }
}


// Load reports when the page opens
document.addEventListener("DOMContentLoaded", () => {

    loadItems();

    loadStats();

});
