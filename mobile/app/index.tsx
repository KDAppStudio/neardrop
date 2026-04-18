import AsyncStorage from '@react-native-async-storage/async-storage';
import { CameraView, useCameraPermissions } from 'expo-camera';
import * as ImagePicker from 'expo-image-picker';
import * as Network from 'expo-network';
import { useEffect, useRef, useState } from 'react';
import {
  ActivityIndicator,
  Alert,
  FlatList,
  KeyboardAvoidingView,
  Platform,
  StatusBar,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

// ── constants ─────────────────────────────────────────────────────────────────
const SERVER_PORT   = 8080;
const HISTORY_KEY   = 'transfer_history';
const ONBOARD_KEY   = 'onboarding_v1';

const C = {
  bg:           '#F5F5F0',
  surface:      '#FFFFFF',
  border:       '#E5E7EB',
  text:         '#111827',
  textSub:      '#6B7280',
  textMuted:    '#9CA3AF',
  green:        '#16A34A',
  greenSoft:    '#DCFCE7',
  greenBorder:  '#86EFAC',
  blue:         '#2563EB',
  purple:       '#7C3AED',
  red:          '#DC2626',
  redSoft:      '#FEE2E2',
  orange:       '#C2410C',
};

// ── onboarding steps ──────────────────────────────────────────────────────────
const STEPS = [
  {
    icon: '💻',
    title: 'Get NearDrop for Windows',
    desc: 'Download and run NearDrop.exe on your laptop. No installation needed — just double-click.',
  },
  {
    icon: '⬛',
    title: 'Scan the QR code',
    desc: 'NearDrop shows a QR code as soon as it starts. Tap Scan QR Code below and point your camera at it.',
  },
  {
    icon: '🚀',
    title: 'Send your files',
    desc: 'Pick photos or videos and they transfer instantly over your home WiFi. No cables, no cloud, no limits.',
  },
];

// ── helpers ───────────────────────────────────────────────────────────────────
function formatBytes(n: number) {
  if (!n) return '—';
  if (n < 1024 * 1024) return (n / 1024).toFixed(1) + ' KB';
  return (n / (1024 * 1024)).toFixed(1) + ' MB';
}

function formatTime(ts: number) {
  const d = new Date(ts);
  const isToday = d.toDateString() === new Date().toDateString();
  const t = d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  return isToday ? `Today ${t}` : `${d.toLocaleDateString()} ${t}`;
}

function getSubnetBase(ip: string): string | null {
  const p = ip.split('.');
  return p.length === 4 ? p.slice(0, 3).join('.') + '.' : null;
}

function fetchWithTimeout(url: string, ms: number): Promise<Response> {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error('timeout')), ms);
    fetch(url)
      .then(r => { clearTimeout(timer); resolve(r); })
      .catch(e => { clearTimeout(timer); reject(e); });
  });
}

function extractIPFromQR(data: string): string | null {
  const m = data.match(/https?:\/\/([\d.]+)/);
  return m ? m[1] : null;
}

function fileIcon(name: string): string {
  const ext = name.split('.').pop()?.toLowerCase() ?? '';
  return ['mp4', 'mov', 'avi', 'mkv', 'hevc', 'wmv', 'm4v'].includes(ext) ? '🎬' : '📷';
}

// ── upload ────────────────────────────────────────────────────────────────────
async function uploadFileXHR(ip: string, asset: ImagePicker.ImagePickerAsset): Promise<boolean> {
  return new Promise(resolve => {
    const fd = new FormData();
    fd.append('image', {
      uri: asset.uri,
      name: asset.fileName || `file_${Date.now()}`,
      type: asset.mimeType || 'application/octet-stream',
    } as any);

    const xhr = new XMLHttpRequest();
    xhr.open('POST', `http://${ip}:${SERVER_PORT}/upload`);
    xhr.timeout = 120000;

    let settled = false;
    const finish = (ok: boolean) => { if (!settled) { settled = true; resolve(ok); } };

    xhr.onreadystatechange = () => {
      if (xhr.readyState === 4) finish(xhr.status >= 200 && xhr.status < 300);
    };
    xhr.onerror   = () => finish(false);
    xhr.ontimeout = () => finish(false);
    xhr.send(fd);
  });
}

async function uploadWithRetry(ip: string, asset: ImagePicker.ImagePickerAsset): Promise<boolean> {
  for (let i = 1; i <= 3; i++) {
    if (await uploadFileXHR(ip, asset)) return true;
    if (i < 3) await new Promise(r => setTimeout(r, 800));
  }
  return false;
}

// ── component ─────────────────────────────────────────────────────────────────
export default function App() {
  const [screen, setScreen] = useState<'home' | 'history' | 'scanner'>('home');

  // connection
  const [serverIP, setServerIP]         = useState('');
  const [ipInput, setIpInput]           = useState('');
  const [detecting, setDetecting]       = useState(false);
  const [connStatus, setConnStatus]     = useState('');
  const [showOther, setShowOther]       = useState(false);

  // upload
  const [uploading, setUploading]       = useState(false);
  const [uploadIdx, setUploadIdx]       = useState(0);
  const [uploadTotal, setUploadTotal]   = useState(0);
  const [uploadName, setUploadName]     = useState('');

  // history
  const [history, setHistory]           = useState<any[]>([]);

  // onboarding
  const [onboardStep, setOnboardStep]   = useState(0);
  const [showOnboard, setShowOnboard]   = useState(false);

  // camera
  const [cameraPermission, requestCameraPermission] = useCameraPermissions();
  const scannedRef = useRef(false);

  useEffect(() => {
    loadHistory();
    AsyncStorage.getItem(ONBOARD_KEY).then(v => { if (!v) setShowOnboard(true); });
  }, []);

  // ── history ───────────────────────────────────────────────────────────────
  async function loadHistory() {
    try {
      const raw = await AsyncStorage.getItem(HISTORY_KEY);
      if (raw) setHistory(JSON.parse(raw));
    } catch (_) {}
  }

  async function addToHistory(entry: any) {
    try {
      const raw = await AsyncStorage.getItem(HISTORY_KEY);
      const list = raw ? JSON.parse(raw) : [];
      const updated = [entry, ...list].slice(0, 100);
      await AsyncStorage.setItem(HISTORY_KEY, JSON.stringify(updated));
      setHistory(updated);
    } catch (_) {}
  }

  async function clearHistory() {
    Alert.alert('Clear history', 'Delete all transfer records?', [
      { text: 'Cancel', style: 'cancel' },
      { text: 'Clear', style: 'destructive', onPress: async () => {
        await AsyncStorage.removeItem(HISTORY_KEY);
        setHistory([]);
      }},
    ]);
  }

  // ── onboarding ────────────────────────────────────────────────────────────
  async function finishOnboarding() {
    await AsyncStorage.setItem(ONBOARD_KEY, '1');
    setShowOnboard(false);
  }

  // ── connection ────────────────────────────────────────────────────────────
  function applyManualIP() {
    const ip = ipInput.trim();
    if (!ip) { setConnStatus('Enter an IP address first.'); return; }
    setServerIP(ip);
    setConnStatus('Connected to ' + ip);
    setShowOther(false);
  }

  async function detectServer() {
    setDetecting(true);
    setConnStatus('Scanning WiFi network...');
    try {
      const net = await Network.getNetworkStateAsync();
      if (!net.isConnected) {
        setConnStatus('Not connected to WiFi.');
        setDetecting(false);
        return;
      }
      const myIP  = await Network.getIpAddressAsync();
      const base  = getSubnetBase(myIP);
      if (!base) {
        setConnStatus('Could not determine subnet. Enter IP manually.');
        setDetecting(false);
        return;
      }
      const checks = Array.from({ length: 254 }, (_, i) =>
        fetchWithTimeout(`http://${base}${i + 1}:${SERVER_PORT}/`, 800)
          .then(r => r.ok ? `${base}${i + 1}` : null)
          .catch(() => null),
      );
      const found = (await Promise.all(checks)).find(Boolean);
      if (found) {
        setServerIP(found);
        setIpInput(found);
        setConnStatus('Connected to ' + found);
        setShowOther(false);
      } else {
        setConnStatus('Server not found. Is NearDrop running on your laptop?');
      }
    } catch (e: any) {
      setConnStatus('Error: ' + e.message);
    }
    setDetecting(false);
  }

  // ── QR scanner ────────────────────────────────────────────────────────────
  async function openScanner() {
    scannedRef.current = false;
    if (!cameraPermission?.granted) {
      const { granted } = await requestCameraPermission();
      if (!granted) {
        Alert.alert('Camera permission required', 'Please allow camera access in Settings.');
        return;
      }
    }
    setScreen('scanner');
  }

  function handleQRScanned({ data }: { data: string }) {
    if (scannedRef.current) return;
    scannedRef.current = true;
    const ip = extractIPFromQR(data);
    if (ip) {
      setServerIP(ip);
      setIpInput(ip);
      setConnStatus('Connected to ' + ip);
      setScreen('home');
    } else {
      Alert.alert('Invalid QR', 'This QR code is not from NearDrop.', [
        { text: 'Try again', onPress: () => { scannedRef.current = false; } },
        { text: 'Cancel',    onPress: () => setScreen('home') },
      ]);
    }
  }

  // ── upload ────────────────────────────────────────────────────────────────
  async function pickAndSend(mediaType: 'images' | 'videos') {
    if (!serverIP.trim()) {
      Alert.alert('Not connected', 'Scan the QR code or enter a server IP first.');
      return;
    }
    const { status } = await ImagePicker.requestMediaLibraryPermissionsAsync();
    if (status !== 'granted') {
      Alert.alert('Permission denied', 'Allow photo library access in Settings.');
      return;
    }
    const result = await ImagePicker.launchImageLibraryAsync({
      mediaTypes: [mediaType],
      allowsMultipleSelection: true,
      quality: 1,
    });
    if (result.canceled || !result.assets?.length) return;

    const assets = result.assets;
    setUploading(true);
    setUploadTotal(assets.length);
    let ok = 0, fail = 0;

    for (let i = 0; i < assets.length; i++) {
      const a = assets[i];
      setUploadIdx(i + 1);
      setUploadName(a.fileName || 'file');
      const success = await uploadWithRetry(serverIP, a);
      if (i < assets.length - 1) await new Promise(r => setTimeout(r, 300));
      await addToHistory({
        id: Date.now() + i,
        filename: a.fileName || `file_${Date.now()}`,
        size: a.fileSize,
        timestamp: Date.now(),
        serverIP,
        status: success ? 'success' : 'failed',
      });
      if (success) ok++; else fail++;
    }

    setUploading(false);
    setUploadIdx(0);
    setUploadTotal(0);
    setUploadName('');

    if (fail === 0)      Alert.alert('Done ✓', `${ok} file${ok > 1 ? 's' : ''} saved to your laptop.`);
    else if (ok === 0)   Alert.alert('Failed', 'Upload failed. Is NearDrop running on your laptop?');
    else                 Alert.alert('Partial', `${ok} sent, ${fail} failed.`);
  }

  // ── render: QR scanner (full screen, no tab bar) ──────────────────────────
  if (screen === 'scanner') {
    return (
      <View style={s.scanFull}>
        <StatusBar barStyle="light-content" backgroundColor="#000" />
        <CameraView
          style={StyleSheet.absoluteFillObject}
          facing="back"
          barcodeScannerSettings={{ barcodeTypes: ['qr'] }}
          onBarcodeScanned={handleQRScanned}
        />
        <View style={s.scanUI}>
          <Text style={s.scanTitle}>Scan QR Code</Text>
          <Text style={s.scanSub}>Point at the QR code on your laptop screen</Text>
          <View style={s.scanBox}>
            <View style={[s.corner, { top: 0, left: 0,  borderTopWidth: 3,    borderLeftWidth: 3  }]} />
            <View style={[s.corner, { top: 0, right: 0, borderTopWidth: 3,    borderRightWidth: 3 }]} />
            <View style={[s.corner, { bottom: 0, left: 0,  borderBottomWidth: 3, borderLeftWidth: 3  }]} />
            <View style={[s.corner, { bottom: 0, right: 0, borderBottomWidth: 3, borderRightWidth: 3 }]} />
          </View>
          <TouchableOpacity style={s.scanCancel} onPress={() => setScreen('home')}>
            <Text style={s.scanCancelTxt}>Cancel</Text>
          </TouchableOpacity>
        </View>
      </View>
    );
  }

  const isConnected  = !!serverIP;
  const uploadPct    = uploadTotal > 0 ? uploadIdx / uploadTotal : 0;

  // ── render: main app ──────────────────────────────────────────────────────
  return (
    <SafeAreaView style={s.root} edges={['top', 'bottom']}>
      <StatusBar barStyle="dark-content" backgroundColor={C.bg} />

      {/* ── Onboarding bottom sheet ──────────────────────────────────────── */}
      {showOnboard && (
        <View style={s.onboardOverlay}>
          <View style={s.onboardSheet}>
            {/* Step */}
            <View style={s.onboardBody}>
              <Text style={s.onboardIcon}>{STEPS[onboardStep].icon}</Text>
              <Text style={s.onboardTitle}>{STEPS[onboardStep].title}</Text>
              <Text style={s.onboardDesc}>{STEPS[onboardStep].desc}</Text>
            </View>
            {/* Dots */}
            <View style={s.dots}>
              {STEPS.map((_, i) => (
                <View key={i} style={[s.dot, i === onboardStep && s.dotActive]} />
              ))}
            </View>
            {/* Buttons */}
            <TouchableOpacity
              style={s.onboardPrimary}
              onPress={() => onboardStep < STEPS.length - 1 ? setOnboardStep(n => n + 1) : finishOnboarding()}
            >
              <Text style={s.onboardPrimaryTxt}>
                {onboardStep < STEPS.length - 1 ? 'Next  →' : 'Get Started'}
              </Text>
            </TouchableOpacity>
            <TouchableOpacity onPress={finishOnboarding} style={s.onboardSkip}>
              <Text style={s.onboardSkipTxt}>Skip</Text>
            </TouchableOpacity>
          </View>
        </View>
      )}

      <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>

        {/* ════════════════ HOME SCREEN ════════════════ */}
        {screen === 'home' && (
          <View style={s.screen}>

            {/* Header */}
            <View style={s.header}>
              <Text style={s.appName}>NearDrop</Text>
              <Text style={s.appTagline}>WiFi transfer · No cables · No cloud</Text>
            </View>

            {/* Connection card */}
            <View style={[s.card, isConnected && s.cardConnected]}>

              {/* Status indicator row */}
              <View style={s.statusRow}>
                <View style={[s.dot2, isConnected ? s.dot2On : s.dot2Off]} />
                <Text style={[s.statusLabel, isConnected ? s.statusOn : s.statusOff]}>
                  {isConnected ? 'Connected' : 'Not connected'}
                </Text>
                {isConnected && (
                  <Text style={s.statusIP}>{serverIP}</Text>
                )}
              </View>

              {/* QR button — primary action */}
              <TouchableOpacity style={s.qrBtn} onPress={openScanner} activeOpacity={0.85}>
                <Text style={s.qrBtnText}>
                  {isConnected ? '⬛  Scan Different QR' : '⬛  Scan QR Code'}
                </Text>
              </TouchableOpacity>

              {/* Toggle for other options */}
              <TouchableOpacity style={s.otherToggle} onPress={() => setShowOther(v => !v)}>
                <Text style={s.otherToggleTxt}>
                  {showOther ? '▲  Hide options' : '▼  Other connection options'}
                </Text>
              </TouchableOpacity>

              {showOther && (
                <View style={s.otherSection}>
                  {/* Auto-detect */}
                  <TouchableOpacity style={s.outlineBtn} onPress={detectServer} disabled={detecting}>
                    {detecting
                      ? <ActivityIndicator size="small" color={C.blue} />
                      : <Text style={s.outlineBtnTxt}>Auto-detect server</Text>}
                  </TouchableOpacity>

                  {/* Manual IP row */}
                  <View style={s.ipRow}>
                    <Text style={s.ipPre}>http://</Text>
                    <TextInput
                      style={s.ipInput}
                      placeholder="192.168.1.25"
                      placeholderTextColor={C.textMuted}
                      value={ipInput}
                      onChangeText={setIpInput}
                      keyboardType="numeric"
                      autoCorrect={false}
                      returnKeyType="done"
                      onSubmitEditing={applyManualIP}
                    />
                    <Text style={s.ipSuf}>:{SERVER_PORT}</Text>
                    <TouchableOpacity style={s.setBtn} onPress={applyManualIP}>
                      <Text style={s.setBtnTxt}>Set</Text>
                    </TouchableOpacity>
                  </View>

                  {!isConnected && connStatus !== '' && (
                    <Text style={s.connMsg}>{connStatus}</Text>
                  )}
                </View>
              )}

              {isConnected && connStatus !== '' && (
                <Text style={s.connectedMsg}>✓  {connStatus}</Text>
              )}
            </View>

            {/* Send buttons */}
            <View style={s.sendRow}>
              <TouchableOpacity
                style={[s.sendBtn, s.sendPhoto, (!isConnected || uploading) && s.sendDisabled]}
                onPress={() => pickAndSend('images')}
                disabled={!isConnected || uploading}
                activeOpacity={0.85}
              >
                <Text style={s.sendIcon}>📷</Text>
                <Text style={s.sendLabel}>Photos</Text>
              </TouchableOpacity>
              <TouchableOpacity
                style={[s.sendBtn, s.sendVideo, (!isConnected || uploading) && s.sendDisabled]}
                onPress={() => pickAndSend('videos')}
                disabled={!isConnected || uploading}
                activeOpacity={0.85}
              >
                <Text style={s.sendIcon}>🎬</Text>
                <Text style={s.sendLabel}>Videos</Text>
              </TouchableOpacity>
            </View>

            {/* Upload progress */}
            {uploading && (
              <View style={s.progressCard}>
                <View style={s.progressTop}>
                  <Text style={s.progressLbl}>Uploading {uploadIdx} / {uploadTotal}</Text>
                  <Text style={s.progressPct}>{Math.round(uploadPct * 100)}%</Text>
                </View>
                <View style={s.progressTrack}>
                  <View style={[s.progressFill, { width: `${uploadPct * 100}%` }]} />
                </View>
                <Text style={s.progressFile} numberOfLines={1}>{uploadName}</Text>
              </View>
            )}

            {/* Hint when not connected */}
            {!isConnected && !uploading && (
              <View style={s.hintBox}>
                <Text style={s.hintTxt}>
                  Open NearDrop on your laptop, then tap{' '}
                  <Text style={s.hintBold}>Scan QR Code</Text> above.
                </Text>
              </View>
            )}

          </View>
        )}

        {/* ════════════════ HISTORY SCREEN ════════════════ */}
        {screen === 'history' && (
          <View style={s.screen}>
            <View style={s.histHead}>
              <Text style={s.appName}>History</Text>
              {history.length > 0 && (
                <TouchableOpacity onPress={clearHistory}>
                  <Text style={s.clearTxt}>Clear all</Text>
                </TouchableOpacity>
              )}
            </View>

            {history.length === 0 ? (
              <View style={s.empty}>
                <Text style={s.emptyIcon}>📂</Text>
                <Text style={s.emptyTitle}>No transfers yet</Text>
                <Text style={s.emptyDesc}>Files you send will appear here</Text>
              </View>
            ) : (
              <FlatList
                data={history}
                keyExtractor={item => String(item.id)}
                contentContainerStyle={{ paddingBottom: 20 }}
                renderItem={({ item }) => (
                  <View style={s.histItem}>
                    <Text style={s.histItemIcon}>{fileIcon(item.filename)}</Text>
                    <View style={s.histItemBody}>
                      <Text style={s.histItemName} numberOfLines={1}>{item.filename}</Text>
                      <Text style={s.histItemMeta}>{formatBytes(item.size)}  ·  {formatTime(item.timestamp)}</Text>
                      <Text style={s.histItemIP}>{item.serverIP}</Text>
                    </View>
                    <View style={[s.badge, item.status === 'success' ? s.badgeOk : s.badgeFail]}>
                      <Text style={[s.badgeTxt, item.status === 'success' ? s.badgeOkTxt : s.badgeFailTxt]}>
                        {item.status === 'success' ? 'Sent' : 'Failed'}
                      </Text>
                    </View>
                  </View>
                )}
              />
            )}
          </View>
        )}

      </KeyboardAvoidingView>

      {/* ── Tab bar ──────────────────────────────────────────────────────────── */}
      <View style={s.tabBar}>
        <TouchableOpacity style={s.tab} onPress={() => setScreen('home')}>
          <Text style={[s.tabIcon, screen === 'home' && s.tabIconOn]}>⬆</Text>
          <Text style={[s.tabLbl,  screen === 'home' && s.tabLblOn]}>Transfer</Text>
        </TouchableOpacity>
        <TouchableOpacity style={s.tab} onPress={() => { setScreen('history'); loadHistory(); }}>
          <Text style={[s.tabIcon, screen === 'history' && s.tabIconOn]}>☰</Text>
          <Text style={[s.tabLbl,  screen === 'history' && s.tabLblOn]}>
            History{history.length > 0 ? ` (${history.length})` : ''}
          </Text>
        </TouchableOpacity>
      </View>
    </SafeAreaView>
  );
}

// ── styles ────────────────────────────────────────────────────────────────────
const s = StyleSheet.create({
  root:           { flex: 1, backgroundColor: C.bg },
  screen:         { flex: 1, paddingHorizontal: 20, paddingTop: 8 },

  // ── header
  header:         { marginBottom: 22, marginTop: 6 },
  appName:        { fontSize: 28, fontWeight: '800', color: C.text, letterSpacing: -0.5 },
  appTagline:     { fontSize: 13, color: C.textSub, marginTop: 3 },

  // ── connection card
  card:           { backgroundColor: C.surface, borderRadius: 18, padding: 18, marginBottom: 14, borderWidth: 1, borderColor: C.border },
  cardConnected:  { borderColor: C.greenBorder, backgroundColor: C.greenSoft },

  statusRow:      { flexDirection: 'row', alignItems: 'center', marginBottom: 14 },
  dot2:           { width: 9, height: 9, borderRadius: 5, marginRight: 8 },
  dot2On:         { backgroundColor: C.green },
  dot2Off:        { backgroundColor: C.textMuted },
  statusLabel:    { fontSize: 14, fontWeight: '600', flex: 1 },
  statusOn:       { color: C.green },
  statusOff:      { color: C.textSub },
  statusIP:       { fontSize: 12, color: C.green, fontFamily: Platform.OS === 'ios' ? 'Courier New' : 'monospace' },

  qrBtn:          { backgroundColor: C.green, borderRadius: 13, paddingVertical: 15, alignItems: 'center', marginBottom: 10 },
  qrBtnText:      { color: '#fff', fontSize: 16, fontWeight: '700' },

  otherToggle:    { alignItems: 'center', paddingVertical: 6 },
  otherToggleTxt: { fontSize: 12, color: C.textMuted },

  otherSection:   { marginTop: 10, gap: 10 },
  outlineBtn:     { borderWidth: 1.5, borderColor: C.blue, borderRadius: 11, paddingVertical: 12, alignItems: 'center' },
  outlineBtnTxt:  { color: C.blue, fontSize: 14, fontWeight: '600' },

  ipRow:          { flexDirection: 'row', alignItems: 'center', backgroundColor: C.bg, borderRadius: 10, borderWidth: 1, borderColor: C.border, paddingHorizontal: 10, paddingVertical: 4 },
  ipPre:          { fontSize: 13, color: C.textMuted },
  ipInput:        { flex: 1, fontSize: 14, color: C.text, fontWeight: '500', paddingHorizontal: 4, paddingVertical: 8 },
  ipSuf:          { fontSize: 13, color: C.textMuted },
  setBtn:         { backgroundColor: C.blue, borderRadius: 8, paddingHorizontal: 13, paddingVertical: 7, marginLeft: 6 },
  setBtnTxt:      { color: '#fff', fontSize: 13, fontWeight: '600' },

  connMsg:        { fontSize: 12, color: C.orange, textAlign: 'center', marginTop: 4 },
  connectedMsg:   { fontSize: 12, color: C.green, marginTop: 10 },

  // ── send buttons
  sendRow:        { flexDirection: 'row', gap: 12, marginBottom: 14 },
  sendBtn:        { flex: 1, borderRadius: 18, paddingVertical: 22, alignItems: 'center', gap: 8 },
  sendPhoto:      { backgroundColor: C.text },
  sendVideo:      { backgroundColor: C.purple },
  sendDisabled:   { opacity: 0.35 },
  sendIcon:       { fontSize: 30 },
  sendLabel:      { color: '#fff', fontSize: 15, fontWeight: '700' },

  // ── progress card
  progressCard:   { backgroundColor: C.surface, borderRadius: 14, padding: 16, borderWidth: 1, borderColor: C.border, marginBottom: 14 },
  progressTop:    { flexDirection: 'row', justifyContent: 'space-between', marginBottom: 8 },
  progressLbl:    { fontSize: 13, fontWeight: '600', color: C.text },
  progressPct:    { fontSize: 13, fontWeight: '700', color: C.blue },
  progressTrack:  { height: 6, backgroundColor: C.border, borderRadius: 3, overflow: 'hidden', marginBottom: 8 },
  progressFill:   { height: 6, backgroundColor: C.blue, borderRadius: 3 },
  progressFile:   { fontSize: 12, color: C.textSub },

  // ── hint
  hintBox:        { backgroundColor: C.surface, borderRadius: 12, padding: 14, borderWidth: 1, borderColor: C.border },
  hintTxt:        { fontSize: 13, color: C.textSub, textAlign: 'center', lineHeight: 20 },
  hintBold:       { fontWeight: '700', color: C.text },

  // ── history
  histHead:       { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16, marginTop: 4 },
  clearTxt:       { fontSize: 14, color: C.red, fontWeight: '500' },
  empty:          { flex: 1, alignItems: 'center', justifyContent: 'center', paddingBottom: 80 },
  emptyIcon:      { fontSize: 52, marginBottom: 14 },
  emptyTitle:     { fontSize: 18, fontWeight: '700', color: C.text, marginBottom: 6 },
  emptyDesc:      { fontSize: 14, color: C.textSub },

  histItem:       { backgroundColor: C.surface, borderRadius: 14, padding: 14, marginBottom: 10, flexDirection: 'row', alignItems: 'center', borderWidth: 1, borderColor: C.border },
  histItemIcon:   { fontSize: 26, marginRight: 12 },
  histItemBody:   { flex: 1, marginRight: 10 },
  histItemName:   { fontSize: 14, fontWeight: '600', color: C.text, marginBottom: 3 },
  histItemMeta:   { fontSize: 12, color: C.textSub },
  histItemIP:     { fontSize: 11, color: C.textMuted, marginTop: 2 },

  badge:          { paddingHorizontal: 10, paddingVertical: 5, borderRadius: 20 },
  badgeOk:        { backgroundColor: C.greenSoft },
  badgeFail:      { backgroundColor: C.redSoft },
  badgeTxt:       { fontSize: 12, fontWeight: '700' },
  badgeOkTxt:     { color: C.green },
  badgeFailTxt:   { color: C.red },

  // ── tab bar
  tabBar:         { flexDirection: 'row', borderTopWidth: 1, borderTopColor: C.border, backgroundColor: C.surface, paddingBottom: Platform.OS === 'ios' ? 24 : 10, paddingTop: 10 },
  tab:            { flex: 1, alignItems: 'center' },
  tabIcon:        { fontSize: 20, color: C.textMuted, marginBottom: 2 },
  tabIconOn:      { color: C.text },
  tabLbl:         { fontSize: 11, color: C.textMuted },
  tabLblOn:       { color: C.text, fontWeight: '700' },

  // ── QR scanner
  scanFull:       { flex: 1, backgroundColor: '#000' },
  scanUI:         { ...StyleSheet.absoluteFillObject, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 32 },
  scanTitle:      { fontSize: 24, fontWeight: '800', color: '#fff', marginBottom: 8 },
  scanSub:        { fontSize: 14, color: 'rgba(255,255,255,0.65)', textAlign: 'center', marginBottom: 44 },
  scanBox:        { width: 240, height: 240, marginBottom: 48 },
  corner:         { position: 'absolute', width: 28, height: 28, borderColor: '#22c55e' },
  scanCancel:     { backgroundColor: 'rgba(255,255,255,0.15)', borderWidth: 1, borderColor: 'rgba(255,255,255,0.25)', borderRadius: 14, paddingVertical: 14, paddingHorizontal: 48 },
  scanCancelTxt:  { color: '#fff', fontSize: 16, fontWeight: '600' },

  // ── onboarding
  onboardOverlay: { ...StyleSheet.absoluteFillObject, backgroundColor: 'rgba(0,0,0,0.6)', zIndex: 100, justifyContent: 'flex-end' },
  onboardSheet:   { backgroundColor: C.surface, borderTopLeftRadius: 28, borderTopRightRadius: 28, padding: 32, paddingBottom: Platform.OS === 'ios' ? 52 : 36 },
  onboardBody:    { alignItems: 'center', marginBottom: 28 },
  onboardIcon:    { fontSize: 68, marginBottom: 18 },
  onboardTitle:   { fontSize: 22, fontWeight: '800', color: C.text, textAlign: 'center', marginBottom: 10 },
  onboardDesc:    { fontSize: 15, color: C.textSub, textAlign: 'center', lineHeight: 22 },
  dots:           { flexDirection: 'row', justifyContent: 'center', gap: 6, marginBottom: 28 },
  dot:            { width: 7, height: 7, borderRadius: 4, backgroundColor: C.border },
  dotActive:      { backgroundColor: C.text, width: 20 },
  onboardPrimary: { backgroundColor: C.text, borderRadius: 14, paddingVertical: 16, alignItems: 'center', marginBottom: 4 },
  onboardPrimaryTxt: { color: '#fff', fontSize: 16, fontWeight: '700' },
  onboardSkip:    { paddingVertical: 10, alignItems: 'center' },
  onboardSkipTxt: { color: C.textMuted, fontSize: 14 },
});
