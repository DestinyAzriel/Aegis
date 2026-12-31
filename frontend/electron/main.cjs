const { app, BrowserWindow, dialog } = require('electron')
const path = require('path')
const { spawn } = require('child_process')
const { exec } = require('child_process')
const fs = require('fs')

let mainWindow
let backendProcess

// Check if running as administrator (Windows)
function isAdmin() {
    if (process.platform === 'win32') {
        try {
            exec('net session', (error) => {
                if (error) {
                    showAdminWarning()
                }
            })
        } catch (e) {
            showAdminWarning()
        }
    }
}

function showAdminWarning() {
    dialog.showMessageBox({
        type: 'warning',
        title: 'Administrator Privileges Required',
        message: 'Physical Drive Access Requires Admin Rights',
        detail: 'To scan physical drives, please run this application as Administrator. Right-click the app and select "Run as administrator".\n\nYou can still scan disk images and folders without admin rights.',
        buttons: ['Continue Anyway', 'Exit']
    }).then(result => {
        if (result.response === 1) {
            app.quit()
        }
    })
}

function startBackend() {
    const isDev = !app.isPackaged

    if (isDev) {
        // Development: Python is already running separately
        console.log('Development mode: Backend should be running separately')
        return
    }

    // Production: Start standalone backend executable
    const backendPath = path.join(process.resourcesPath, 'backend', 'aegis-backend.exe')
    console.log('Starting backend from:', backendPath)

    if (!fs.existsSync(backendPath)) {
        dialog.showErrorBox('Startup Error', `Backend not found at: ${backendPath}`);
        return;
    }

    backendProcess = spawn(backendPath, [], {
        cwd: path.dirname(backendPath),
        stdio: 'inherit'
    })

    backendProcess.on('error', (err) => {
        console.error('Failed to start backend:', err)
        dialog.showErrorBox('Backend Error', 'Failed to start the recovery engine. Please check the installation.')
    })
}

function createWindow() {
    mainWindow = new BrowserWindow({
        width: 1400,
        height: 900,
        minWidth: 1200,
        minHeight: 700,
        webPreferences: {
            nodeIntegration: false,
            contextIsolation: true,
            preload: path.join(__dirname, 'preload.cjs')
        },
        icon: path.join(__dirname, '../public/icon.png'),
        title: 'Aegis AI Data Recovery',
        backgroundColor: '#0a0e1a',
        show: false
    })

    // Load the app
    const isDev = !app.isPackaged

    if (isDev) {
        mainWindow.loadURL('http://localhost:5173')
        mainWindow.webContents.openDevTools()
    } else {
        // In production, load from the packaged resources/dist folder
        const indexPath = path.join(process.resourcesPath, 'dist', 'index.html')
        mainWindow.loadFile(indexPath)
    }

    mainWindow.once('ready-to-show', () => {
        mainWindow.show()
    })

    mainWindow.on('closed', () => {
        mainWindow = null
    })
}

app.whenReady().then(() => {
    isAdmin()
    startBackend()
    createWindow()

    app.on('activate', () => {
        if (BrowserWindow.getAllWindows().length === 0) {
            createWindow()
        }
    })
})

app.on('window-all-closed', () => {
    if (backendProcess) {
        backendProcess.kill()
    }
    if (process.platform !== 'darwin') {
        app.quit()
    }
})

app.on('before-quit', () => {
    if (backendProcess) {
        backendProcess.kill()
    }
})
