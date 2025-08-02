// Emergency Lighting Detection - Frontend JavaScript

document.addEventListener('DOMContentLoaded', function() {
    // Initialize tooltips
    var tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    var tooltipList = tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });

    // File upload validation
    const fileInputs = document.querySelectorAll('input[type="file"]');
    fileInputs.forEach(function(input) {
        input.addEventListener('change', function(e) {
            validateFileUpload(e.target);
        });
    });

    // Auto-refresh functionality for processing pages
    if (window.location.pathname.includes('/job/')) {
        initializeAutoRefresh();
    }
});

function validateFileUpload(input) {
    const file = input.files[0];
    if (!file) return;

    // Check file type
    if (file.type !== 'application/pdf') {
        showAlert('Please select a PDF file.', 'danger');
        input.value = '';
        return false;
    }

    // Check file size (50MB limit)
    const maxSize = 50 * 1024 * 1024; // 50MB
    if (file.size > maxSize) {
        showAlert('File size must be less than 50MB.', 'danger');
        input.value = '';
        return false;
    }

    // Show file info
    const fileInfo = document.getElementById('fileInfo');
    if (fileInfo) {
        fileInfo.innerHTML = `
            <div class="alert alert-info">
                <i class="fas fa-file-pdf me-2"></i>
                <strong>${file.name}</strong> (${formatFileSize(file.size)})
            </div>
        `;
    }

    return true;
}

function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

function showAlert(message, type = 'info') {
    const alertContainer = document.getElementById('alertContainer') || document.querySelector('.container');
    const alertHtml = `
        <div class="alert alert-${type} alert-dismissible fade show" role="alert">
            <i class="fas fa-${type === 'danger' ? 'exclamation-circle' : 'info-circle'} me-2"></i>
            ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        </div>
    `;
    
    // Insert at the beginning of the container
    alertContainer.insertAdjacentHTML('afterbegin', alertHtml);
    
    // Auto-remove after 5 seconds
    setTimeout(() => {
        const alert = alertContainer.querySelector('.alert');
        if (alert) {
            alert.remove();
        }
    }, 5000);
}

function initializeAutoRefresh() {
    // Check if this is a processing job page
    const progressBar = document.getElementById('progressBar');
    if (progressBar) {
        // Start auto-refresh for processing jobs
        const jobId = getJobIdFromUrl();
        if (jobId) {
            startAutoRefresh(jobId);
        }
    }
}

function getJobIdFromUrl() {
    const path = window.location.pathname;
    const matches = path.match(/\/job\/(\d+)/);
    return matches ? matches[1] : null;
}

function startAutoRefresh(jobId) {
    const refreshInterval = setInterval(() => {
        fetch(`/api/job/${jobId}/status`)
            .then(response => response.json())
            .then(data => {
                updateJobStatus(data);
                
                // Stop refreshing if job is completed or failed
                if (data.status === 'completed' || data.status === 'failed') {
                    clearInterval(refreshInterval);
                    // Reload page to show results
                    setTimeout(() => {
                        window.location.reload();
                    }, 1000);
                }
            })
            .catch(error => {
                console.error('Error fetching job status:', error);
            });
    }, 3000); // Refresh every 3 seconds

    // Store interval ID for cleanup
    window.autoRefreshInterval = refreshInterval;
}

function updateJobStatus(data) {
    // Update progress bar
    const progressBar = document.getElementById('progressBar');
    if (progressBar && data.progress_percentage !== undefined) {
        progressBar.style.width = data.progress_percentage + '%';
        progressBar.setAttribute('aria-valuenow', data.progress_percentage);
    }

    // Update progress text
    const progressText = document.getElementById('progressText');
    if (progressText && data.total_sheets && data.processed_sheets !== undefined) {
        progressText.textContent = `${data.processed_sheets}/${data.total_sheets} sheets processed`;
    }

    // Update status badge
    const statusBadge = document.querySelector('.badge');
    if (statusBadge && data.status) {
        const statusMap = {
            'pending': { class: 'bg-secondary', icon: 'clock', text: 'Pending' },
            'processing': { class: 'bg-primary', icon: 'spinner fa-spin', text: 'Processing' },
            'completed': { class: 'bg-success', icon: 'check', text: 'Completed' },
            'failed': { class: 'bg-danger', icon: 'times', text: 'Failed' }
        };
        
        const status = statusMap[data.status];
        if (status) {
            statusBadge.className = `badge ${status.class} fs-6`;
            statusBadge.innerHTML = `<i class="fas fa-${status.icon} me-1"></i>${status.text}`;
        }
    }
}

// Chart utilities
function createLightingChart(canvasId, data) {
    const ctx = document.getElementById(canvasId);
    if (!ctx) return;

    const labels = Object.keys(data);
    const counts = labels.map(label => data[label].count || 0);
    const colors = generateColors(labels.length);

    return new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: labels,
            datasets: [{
                data: counts,
                backgroundColor: colors,
                borderWidth: 2
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'bottom'
                },
                tooltip: {
                    callbacks: {
                        afterLabel: function(context) {
                            const label = context.label;
                            const details = data[label];
                            return [
                                `Description: ${details.description || 'N/A'}`,
                                `Mounting: ${details.mounting || 'N/A'}`
                            ];
                        }
                    }
                }
            }
        }
    });
}

function generateColors(count) {
    const baseColors = [
        '#0d6efd', '#6f42c1', '#d63384', '#dc3545', '#fd7e14',
        '#ffc107', '#198754', '#20c997', '#0dcaf0', '#6c757d'
    ];
    
    if (count <= baseColors.length) {
        return baseColors.slice(0, count);
    }
    
    // Generate additional colors if needed
    const colors = [...baseColors];
    for (let i = baseColors.length; i < count; i++) {
        colors.push(`hsl(${(i * 360 / count) % 360}, 70%, 50%)`);
    }
    
    return colors;
}

// Download functionality
function downloadJSON(data, filename) {
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
}

// Cleanup on page unload
window.addEventListener('beforeunload', function() {
    if (window.autoRefreshInterval) {
        clearInterval(window.autoRefreshInterval);
    }
});

// Copy to clipboard functionality
function copyToClipboard(text) {
    if (navigator.clipboard && window.isSecureContext) {
        return navigator.clipboard.writeText(text).then(() => {
            showAlert('Copied to clipboard!', 'success');
        });
    } else {
        // Fallback for older browsers
        const textArea = document.createElement('textarea');
        textArea.value = text;
        document.body.appendChild(textArea);
        textArea.focus();
        textArea.select();
        try {
            document.execCommand('copy');
            showAlert('Copied to clipboard!', 'success');
        } catch (err) {
            showAlert('Failed to copy to clipboard', 'danger');
        }
        document.body.removeChild(textArea);
    }
}

// Smooth scrolling for anchor links
document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener('click', function (e) {
        e.preventDefault();
        const target = document.querySelector(this.getAttribute('href'));
        if (target) {
            target.scrollIntoView({
                behavior: 'smooth',
                block: 'start'
            });
        }
    });
});
