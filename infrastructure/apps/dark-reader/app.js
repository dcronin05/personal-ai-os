document.addEventListener('DOMContentLoaded', async () => {
    const contentArea = document.getElementById('markdown-content');
    const copyBtn = document.getElementById('copy-btn');
    const docList = document.getElementById('doc-list');
    const docTitle = document.getElementById('current-doc-title');
    
    // Fetch manifest
    let manifest = [];
    try {
        const res = await fetch('manifest.json?t=' + new Date().getTime());
        if (res.ok) {
            manifest = await res.json();
        }
    } catch(e) {
        console.error("Could not load manifest", e);
    }

    const urlParams = new URLSearchParams(window.location.search);
    let targetFile = urlParams.get('file');

    // Default to first item if none specified
    if (!targetFile && manifest.length > 0) {
        targetFile = manifest[0].file;
    } else if (!targetFile) {
        targetFile = 'draft.md';
    }

    // Populate sidebar
    if (docList) {
        docList.innerHTML = '';
        manifest.forEach(item => {
            const a = document.createElement('a');
            a.href = `?file=${item.file}`;
            a.className = `doc-item ${item.file === targetFile ? 'active' : ''}`;
            a.innerHTML = `
                <span class="doc-icon">📝</span>
                <span class="doc-title">${item.title}</span>
            `;
            docList.appendChild(a);

            if (item.file === targetFile && docTitle) {
                docTitle.innerText = item.title;
            }
        });
    }

    if (docTitle && (!docTitle.innerText || docTitle.innerText === 'Columbus Essay Draft')) {
        docTitle.innerText = targetFile; // Fallback title
    }

    // Fetch and render the markdown file
    async function loadDocument(filename) {
        try {
            contentArea.innerHTML = '<div class="loading-pulse">Loading draft...</div>';
            
            // Add cache busting query param
            const response = await fetch(`${filename}?t=${new Date().getTime()}`);
            if (!response.ok) throw new Error('Could not fetch document');
            
            const markdownText = await response.text();
            
            // Parse markdown with marked.js
            const htmlContent = marked.parse(markdownText);
            
            // Add a small delay for smooth transition effect
            setTimeout(() => {
                contentArea.innerHTML = htmlContent;
                contentArea.style.opacity = 0;
                
                // Fade in effect
                let opacity = 0;
                const fadeInterval = setInterval(() => {
                    if (opacity >= 1) {
                        clearInterval(fadeInterval);
                    }
                    contentArea.style.opacity = opacity;
                    opacity += 0.1;
                }, 30);
            }, 300);
            
        } catch (error) {
            console.error(error);
            contentArea.innerHTML = `
                <div style="text-align: center; color: #ef4444; padding: 2rem;">
                    <h2>Error Loading Document</h2>
                    <p>Make sure the file exists and the server is running.</p>
                </div>
            `;
        }
    }

    // Copy to clipboard functionality
    if (copyBtn) {
        copyBtn.addEventListener('click', async () => {
            try {
                const response = await fetch(targetFile);
                const markdownText = await response.text();
                await navigator.clipboard.writeText(markdownText);
                
                const originalText = copyBtn.innerHTML;
                copyBtn.innerHTML = `
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="20 6 9 17 4 12"></polyline></svg>
                    Copied!
                `;
                copyBtn.style.background = '#10b981';
                copyBtn.style.boxShadow = '0 0 15px rgba(16, 185, 129, 0.4)';
                
                setTimeout(() => {
                    copyBtn.innerHTML = originalText;
                    copyBtn.style.background = '';
                    copyBtn.style.boxShadow = '';
                }, 2000);
            } catch (err) {
                console.error('Failed to copy text: ', err);
                alert('Failed to copy to clipboard. Ensure your browser allows clipboard access over HTTP, or use HTTPS/localhost.');
            }
        });
    }

    loadDocument(targetFile);
});
