const { app, BrowserWindow, shell } = require('electron')
const { spawn } = require('child_process')
const path = require('path')
const net = require('net')

const BACKEND_PORT = 18920
const DEV_URL = 'http://localhost:5173'
const isDev = !app.isPackaged

let mainWindow = null
let pythonProcess = null

// ── Find a free port (for future use) ──────────────────────────────────────
function findFreePort(startPort) {
  return new Promise((resolve, reject) => {
    const server = net.createServer()
    server.listen(startPort, '127.0.0.1', () => {
      const port = server.address().port
      server.close(() => resolve(port))
    })
    server.on('error', () => resolve(findFreePort(startPort + 1)))
  })
}

// ── Start Python backend ───────────────────────────────────────────────────
function startPythonBackend() {
  let pythonPath, appDir

  if (isDev) {
    // Development: use venv python
    pythonPath = path.join(__dirname, '..', 'backend', '.venv', 'bin', 'python')
    appDir = path.join(__dirname, '..', 'backend')
  } else {
    // Production: use bundled Python executable
    pythonPath = path.join(process.resourcesPath, 'backend', 'workbench-backend')
    appDir = path.join(process.resourcesPath, 'backend')
  }

  const args = ['-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', String(BACKEND_PORT)]

  console.log(`[Electron] Starting Python backend: ${pythonPath} ${args.join(' ')}`)

  pythonProcess = spawn(isDev ? pythonPath : pythonPath, isDev ? args : ['--port', String(BACKEND_PORT)], {
    cwd: appDir,
    stdio: ['pipe', 'pipe', 'pipe'],
  })

  pythonProcess.stdout.on('data', (data) => {
    console.log(`[Python] ${data.toString().trim()}`)
  })

  pythonProcess.stderr.on('data', (data) => {
    console.log(`[Python] ${data.toString().trim()}`)
  })

  pythonProcess.on('error', (err) => {
    console.error('[Electron] Failed to start Python backend:', err)
  })

  pythonProcess.on('exit', (code) => {
    console.log(`[Python] Backend exited with code ${code}`)
    pythonProcess = null
  })
}

// ── Wait for backend to be ready ───────────────────────────────────────────
function waitForBackend(port, retries = 30) {
  return new Promise((resolve, reject) => {
    let attempts = 0
    const check = () => {
      const client = net.createConnection({ port, host: '127.0.0.1' }, () => {
        client.end()
        resolve()
      })
      client.on('error', () => {
        attempts++
        if (attempts >= retries) {
          reject(new Error('Backend failed to start'))
        } else {
          setTimeout(check, 500)
        }
      })
    }
    check()
  })
}

// ── Create main window ─────────────────────────────────────────────────────
function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1400,
    height: 900,
    minWidth: 1000,
    minHeight: 700,
    titleBarStyle: 'hiddenInset',   // macOS: clean title bar
    trafficLightPosition: { x: 16, y: 16 },
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
    },
  })

  if (isDev) {
    mainWindow.loadURL(DEV_URL)
  } else {
    // Production: backend serves both API and frontend
    mainWindow.loadURL(`http://127.0.0.1:${BACKEND_PORT}`)
  }

  // Open external links in system browser
  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    shell.openExternal(url)
    return { action: 'deny' }
  })

  mainWindow.on('closed', () => {
    mainWindow = null
  })
}

// ── App lifecycle ──────────────────────────────────────────────────────────
app.whenReady().then(async () => {
  startPythonBackend()

  try {
    await waitForBackend(BACKEND_PORT)
    console.log('[Electron] Backend is ready!')
  } catch (err) {
    console.error('[Electron] Backend failed to start:', err)
  }

  createWindow()

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow()
    }
  })
})

app.on('window-all-closed', () => {
  if (pythonProcess) {
    pythonProcess.kill()
    pythonProcess = null
  }
  if (process.platform !== 'darwin') {
    app.quit()
  }
})

app.on('before-quit', () => {
  if (pythonProcess) {
    pythonProcess.kill()
    pythonProcess = null
  }
})
