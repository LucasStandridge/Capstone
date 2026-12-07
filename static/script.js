console.log("SCRIPT LOADED");

window.addEventListener("DOMContentLoaded", () => {

    console.log("DOM READY");

    document.querySelectorAll(".ai-protected")
        .forEach(p => {
            console.log("Text found")

            const filename = p.dataset.file
            const fetch_name = `/protected-text/${filename}`
            fetch(fetch_name)
                .then(response => response.text())
                .then(response => p.textContent = response)
        })
        .forEach(img => {

            console.log("image found");

            const filename =
                img.src.split('/').pop();

            console.log(filename);

        });
});