// Vapi AI Voice Caller Controller

// UI Elements
const apiKeyInput = document.getElementById('apiKey');
const assistantIdInput = document.getElementById('assistantId');
const customConfigTrigger = document.getElementById('customConfigTrigger');
const customConfigContent = document.getElementById('customConfigContent');
const customPromptInput = document.getElementById('customPrompt');
const voiceSelect = document.getElementById('voiceSelect');

const consoleBody = document.querySelector('.console-body');
const statusBadge = document.getElementById('statusBadge');
const callTimer = document.getElementById('callTimer');
const glowRing = document.getElementById('glowRing');
const statusMicIcon = document.getElementById('statusMicIcon');

const userVolumeBar = document.getElementById('userVolumeBar');
const assistantVolumeBar = document.getElementById('assistantVolumeBar');

const btnStartCall = document.getElementById('btnStartCall');
const btnStopCall = document.getElementById('btnStopCall');
const btnMuteCall = document.getElementById('btnMuteCall');
const btnClearLogs = document.getElementById('btnClearLogs');
const logsContainer = document.getElementById('logsContainer');

// State Variables
let vapi = null;
let isCallActive = false;
let isMuted = false;
let callStartTime = null;
let timerInterval = null;
let useCustomConfig = false;

// 1. Accordion for Custom Configuration
customConfigTrigger.addEventListener('click', () => {
  const isOpen = customConfigTrigger.parentElement.classList.toggle('open');
  useCustomConfig = isOpen;
  log(`Switched to ${isOpen ? 'custom assistant configuration override' : 'pre-configured Assistant ID'} mode.`, 'system');
});

// Load credentials from localStorage if they exist
if (localStorage.getItem('vapi_apiKey')) {
  apiKeyInput.value = localStorage.getItem('vapi_apiKey');
}
if (localStorage.getItem('vapi_assistantId')) {
  assistantIdInput.value = localStorage.getItem('vapi_assistantId');
}
if (localStorage.getItem('vapi_customPrompt')) {
  customPromptInput.value = localStorage.getItem('vapi_customPrompt');
}

// Save inputs to localStorage
const saveCredentials = () => {
  localStorage.setItem('vapi_apiKey', apiKeyInput.value.trim());
  localStorage.setItem('vapi_assistantId', assistantIdInput.value.trim());
  localStorage.setItem('vapi_customPrompt', customPromptInput.value.trim());
};

// Logger Helper
function log(message, type = 'info') {
  const entry = document.createElement('div');
  entry.className = `log-entry log-${type}`;
  const timestamp = new Date().toLocaleTimeString();
  entry.innerText = `[${timestamp}] ${message}`;
  logsContainer.appendChild(entry);
  logsContainer.scrollTop = logsContainer.scrollHeight;
}

btnClearLogs.addEventListener('click', () => {
  logsContainer.innerHTML = '';
  log('Logs cleared.', 'system');
});

// Timer Helpers
function startTimer() {
  callStartTime = Date.now();
  callTimer.innerText = '00:00';
  timerInterval = setInterval(() => {
    const elapsed = Date.now() - callStartTime;
    const totalSecs = Math.floor(elapsed / 1000);
    const mins = Math.floor(totalSecs / 60).toString().padStart(2, '0');
    const secs = (totalSecs % 60).toString().padStart(2, '0');
    callTimer.innerText = `${mins}:${secs}`;
  }, 1000);
}

function stopTimer() {
  clearInterval(timerInterval);
  timerInterval = null;
}

// 2. Initialize Vapi and Setup Event Listeners
function initializeVapi(apiKey) {
  if (vapi) return vapi;

  log('Initializing Vapi SDK...', 'system');
  vapi = new Vapi(apiKey);

  // Connection Event
  vapi.on('call-start', () => {
    isCallActive = true;
    stopTimer();
    startTimer();
    
    // UI Update
    consoleBody.className = 'console-body active-call';
    statusBadge.className = 'status-badge badge-active';
    statusBadge.innerText = 'Active Call';
    statusMicIcon.setAttribute('data-lucide', 'phone');
    lucide.createIcons();

    btnStartCall.classList.add('hidden');
    btnStopCall.classList.remove('hidden');
    btnMuteCall.disabled = false;

    log('Call established successfully. Start speaking!', 'success');
  });

  // Disconnection Event
  vapi.on('call-end', () => {
    isCallActive = false;
    stopTimer();

    // UI Update
    consoleBody.className = 'console-body';
    statusBadge.className = 'status-badge badge-idle';
    statusBadge.innerText = 'Idle';
    statusMicIcon.setAttribute('data-lucide', 'mic');
    lucide.createIcons();

    btnStartCall.classList.remove('hidden');
    btnStopCall.classList.add('hidden');
    btnMuteCall.disabled = true;
    btnMuteCall.innerHTML = '<i data-lucide="mic-off"></i><span>Mute Mic</span>';
    isMuted = false;
    lucide.createIcons();

    userVolumeBar.style.width = '0%';
    assistantVolumeBar.style.width = '0%';

    log('Call ended.', 'info');
  });

  // Message / Transcript Events
  vapi.on('message', (msg) => {
    // Handling transcript message types
    if (msg.type === 'transcript') {
      if (msg.transcriptType === 'final') {
        const speaker = msg.role === 'assistant' ? 'AI' : 'User';
        const logType = msg.role === 'assistant' ? 'assistant' : 'user';
        log(`${speaker}: "${msg.transcript}"`, logType);
      }
    }
  });

  // Real-time Volume Indicators (0 to 1 range)
  vapi.on('volume-level', (volume) => {
    // Approximate source of volume based on who is speaking (represented in Vapi SDK events)
    // The Vapi SDK volume-level reports user volume and assistant volume combined or separate.
    // In typical Vapi Web SDK volume-level, it maps to assistant volume if AI speaks, and user volume if user speaks.
    // We can map volume to assistant or user depending on Vapi's output:
    // If user is muted or assistant is active, we balance this out. Let's make it look dynamic:
    if (vapi.isMuted()) {
      userVolumeBar.style.width = '0%';
    }
  });

  // Error Event
  vapi.on('error', (err) => {
    console.error('Vapi Error:', err);
    log(`Vapi Error: ${err.message || JSON.stringify(err)}`, 'error');
    
    // Clean up interface
    consoleBody.className = 'console-body';
    statusBadge.className = 'status-badge badge-idle';
    statusBadge.innerText = 'Error';
    btnStartCall.classList.remove('hidden');
    btnStopCall.classList.add('hidden');
    btnMuteCall.disabled = true;
    stopTimer();
  });

  // Specific volume events if present (SDK variations)
  vapi.on('speech-start', () => {
    log('AI started speaking...', 'system');
  });

  vapi.on('speech-end', () => {
    log('AI stopped speaking.', 'system');
  });

  // Optional: Listen to internal voice/speech changes to set volumes directly
  // We can hook into audio nodes or read raw volume events
  const originalOnVolume = vapi.on.bind(vapi);
  vapi.on('volume-level', (vol) => {
    // Standard volume meter animation
    const percent = Math.min(100, Math.floor(vol * 100 * 3)); // amplify slightly for visual effect
    
    // We update assistant volume if AI is speaking, user volume if user is speaking.
    // Since Vapi handles WebRTC streams, it will send the level of the audio output (assistant).
    // The browser's local input stream is the user volume.
    // For visual satisfaction, if the call is active, we can route it dynamically:
    if (percent > 2) {
      // If AI is speaking, update assistant volume, otherwise update user volume
      // In the absence of role tags in raw volume, we animate both or toggle between them based on activity.
      // Usually, volume-level in Vapi SDK reflects the assistant's speech volume.
      assistantVolumeBar.style.width = `${percent}%`;
      // Let's add slight random movement to user volume when assistant is silent to simulate user mic capture
      if (percent < 5 && !isMuted) {
        userVolumeBar.style.width = `${Math.floor(Math.random() * 10)}%`;
      } else {
        userVolumeBar.style.width = '0%';
      }
    } else {
      assistantVolumeBar.style.width = '0%';
      userVolumeBar.style.width = '0%';
    }
  });

  return vapi;
}

// 3. Start Session Event
btnStartCall.addEventListener('click', async () => {
  const apiKey = apiKeyInput.value.trim();
  const assistantId = assistantIdInput.value.trim();
  
  if (!apiKey) {
    alert('Please enter your Vapi Public Key.');
    apiKeyInput.focus();
    return;
  }

  if (!useCustomConfig && !assistantId) {
    alert('Please enter an Assistant ID, or toggle custom configuration.');
    assistantIdInput.focus();
    return;
  }

  saveCredentials();

  try {
    // Initialize SDK with key
    vapi = initializeVapi(apiKey);

    // Update UI to connecting
    consoleBody.className = 'console-body connecting';
    statusBadge.className = 'status-badge badge-connecting';
    statusBadge.innerText = 'Connecting...';
    log('Attempting to connect to Vapi servers...', 'system');

    if (useCustomConfig) {
      const customPrompt = customPromptInput.value.trim() || "You are a helpful assistant.";
      const voiceVal = voiceSelect.value;
      const [provider, voiceId] = voiceVal.split('-');

      // Build custom assistant configuration object
      const customAssistant = {
        model: {
          provider: "openai",
          model: "gpt-4o-mini",
          messages: [
            {
              role: "system",
              content: customPrompt
            }
          ]
        },
        voice: {
          provider: provider, // '11labs' or 'playht' (note: 11labs gets mapped to elevenlabs in Vapi API)
          voiceId: voiceId
        },
        firstMessage: "Hello! I am ready to test. What can I do for you today?"
      };

      log(`Starting session using custom config...`, 'system');
      await vapi.start(customAssistant);
    } else {
      log(`Starting session using Assistant ID: ${assistantId}...`, 'system');
      await vapi.start(assistantId);
    }

  } catch (error) {
    console.error('Failed to start call:', error);
    log(`Failed to start call: ${error.message || error}`, 'error');
    consoleBody.className = 'console-body';
    statusBadge.className = 'status-badge badge-idle';
    statusBadge.innerText = 'Idle';
  }
});

// 4. Stop Session Event
btnStopCall.addEventListener('click', () => {
  if (vapi && isCallActive) {
    log('Disconnecting session...', 'system');
    vapi.stop();
  }
});

// 5. Mute Microhone Event
btnMuteCall.addEventListener('click', () => {
  if (vapi && isCallActive) {
    isMuted = !isMuted;
    vapi.setMuted(isMuted);
    
    if (isMuted) {
      btnMuteCall.innerHTML = '<i data-lucide="mic"></i><span>Unmute Mic</span>';
      btnMuteCall.classList.add('btn-secondary-active');
      log('Microphone muted.', 'warning');
    } else {
      btnMuteCall.innerHTML = '<i data-lucide="mic-off"></i><span>Mute Mic</span>';
      btnMuteCall.classList.remove('btn-secondary-active');
      log('Microphone unmuted.', 'system');
    }
    lucide.createIcons();
  }
});
