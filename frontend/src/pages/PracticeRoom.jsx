import React, { useEffect, useRef, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import Nav from '@/components/app/Nav';
import { api, wsSignalUrl, getIceServers } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { Button } from '@/components/ui/button';
import { toast } from 'sonner';
import { Mic, MicOff, Video, VideoOff, PhoneOff, MessageSquare, Send } from 'lucide-react';

const ICE_SERVERS = {
  iceServers: [{ urls: 'stun:stun.l.google.com:19302' }, { urls: 'stun:stun1.l.google.com:19302' }],
};

export default function PracticeRoom() {
  const { roomId } = useParams();
  const nav = useNavigate();
  const { user } = useAuth();
  const [room, setRoom] = useState(null);
  const [connected, setConnected] = useState(false);
  const [peerName, setPeerName] = useState('');
  const [micOn, setMicOn] = useState(true);
  const [camOn, setCamOn] = useState(true);
  const [chatOpen, setChatOpen] = useState(false);
  const [chat, setChat] = useState([]);
  const [chatText, setChatText] = useState('');
  const [prompts, setPrompts] = useState([]);
  const [timer, setTimer] = useState(0);

  const localRef = useRef(null);
  const remoteRef = useRef(null);
  const pcRef = useRef(null);
  const wsRef = useRef(null);
  const localStreamRef = useRef(null);
  const peerIdRef = useRef(null);

  const [followups, setFollowups] = useState([]);
  const [promptLoading, setPromptLoading] = useState(false);

  // Load room + fetch first AI prompt
  useEffect(() => {
    let mounted = true;
    api.get(`/practice/rooms/${roomId}`).then(r => {
      if (!mounted) return;
      setRoom(r.data);
      fetchAiPrompt();
    });
    return () => { mounted = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [roomId]);

  const fetchAiPrompt = async () => {
    setPromptLoading(true);
    try {
      const r = await api.post(`/practice/rooms/${roomId}/prompt-next`);
      setPrompts([r.data.prompt]);
      setFollowups(r.data.followups || []);
      // Broadcast to peer so both sides see the same prompt
      try {
        wsRef.current?.send(JSON.stringify({ type: 'ai-prompt', prompt: r.data.prompt, followups: r.data.followups }));
      } catch {}
    } catch {
      setPrompts(defaultPrompts(''));
    } finally {
      setPromptLoading(false);
    }
  };

  // Session timer
  useEffect(() => {
    if (!connected) return;
    const t = setInterval(() => setTimer(x => x + 1), 1000);
    return () => clearInterval(t);
  }, [connected]);

  // Setup WebRTC + signaling
  useEffect(() => {
    if (!user) return;
    peerIdRef.current = user.id;
    let pc, ws;
    let cancelled = false;

    (async () => {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: true });
        if (cancelled) { stream.getTracks().forEach(t => t.stop()); return; }
        localStreamRef.current = stream;
        if (localRef.current) localRef.current.srcObject = stream;

        pc = new RTCPeerConnection(ICE_SERVERS);
        pcRef.current = pc;
        stream.getTracks().forEach(t => pc.addTrack(t, stream));

        pc.ontrack = (ev) => {
          if (remoteRef.current) remoteRef.current.srcObject = ev.streams[0];
          setConnected(true);
        };

        ws = new WebSocket(wsSignalUrl(roomId, user.id, user.name));
        wsRef.current = ws;

        let targetPeerId = null;

        ws.onopen = () => { /* wait for peers */ };
        ws.onmessage = async (evt) => {
          const msg = JSON.parse(evt.data);
          if (msg.type === 'peers') {
            // If there are existing peers, initiate offer to first one
            if (msg.peers.length > 0) {
              targetPeerId = msg.peers[0];
              const offer = await pc.createOffer();
              await pc.setLocalDescription(offer);
              ws.send(JSON.stringify({ type: 'offer', to: targetPeerId, sdp: offer }));
            }
          } else if (msg.type === 'peer-joined') {
            setPeerName(msg.name || 'Partenaire');
          } else if (msg.type === 'offer') {
            targetPeerId = msg.from;
            await pc.setRemoteDescription(new RTCSessionDescription(msg.sdp));
            const answer = await pc.createAnswer();
            await pc.setLocalDescription(answer);
            ws.send(JSON.stringify({ type: 'answer', to: targetPeerId, sdp: answer }));
          } else if (msg.type === 'answer') {
            await pc.setRemoteDescription(new RTCSessionDescription(msg.sdp));
          } else if (msg.type === 'candidate') {
            try { await pc.addIceCandidate(msg.candidate); } catch {}
          } else if (msg.type === 'chat') {
            setChat(c => [...c, { from: msg.name || 'Partenaire', text: msg.text, me: false }]);
          } else if (msg.type === 'ai-prompt') {
            setPrompts([msg.prompt]);
            setFollowups(msg.followups || []);
          } else if (msg.type === 'peer-left') {
            toast('Votre partenaire a quitté la salle.');
            setConnected(false);
          }
        };

        pc.onicecandidate = (ev) => {
          if (ev.candidate && targetPeerId) {
            ws.send(JSON.stringify({ type: 'candidate', to: targetPeerId, candidate: ev.candidate }));
          }
        };

        pc.onconnectionstatechange = () => {
          if (pc.connectionState === 'connected') setConnected(true);
        };
      } catch (e) {
        toast.error('Impossible d\'accéder à la caméra / au micro');
      }
    })();

    return () => {
      cancelled = true;
      try { ws && ws.close(); } catch {}
      try { pc && pc.close(); } catch {}
      if (localStreamRef.current) localStreamRef.current.getTracks().forEach(t => t.stop());
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, roomId]);

  const toggleMic = () => {
    const s = localStreamRef.current;
    if (!s) return;
    s.getAudioTracks().forEach(t => t.enabled = !t.enabled);
    setMicOn(s.getAudioTracks()[0]?.enabled ?? false);
  };
  const toggleCam = () => {
    const s = localStreamRef.current;
    if (!s) return;
    s.getVideoTracks().forEach(t => t.enabled = !t.enabled);
    setCamOn(s.getVideoTracks()[0]?.enabled ?? false);
  };

  const sendChat = () => {
    if (!chatText.trim() || !wsRef.current) return;
    wsRef.current.send(JSON.stringify({ type: 'chat', text: chatText, name: user.name }));
    setChat(c => [...c, { from: 'Moi', text: chatText, me: true }]);
    setChatText('');
  };

  const leave = async () => {
    try { await api.post(`/practice/rooms/${roomId}/complete`); } catch {}
    nav('/practice');
  };

  const fmt = (s) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;

  return (
    <div className="min-h-screen bg-slate text-bone">
      <div className="glass-nav sticky top-0 z-40 border-b border-white/10 bg-slate/70">
        <div className="max-w-[1360px] mx-auto px-6 md:px-10 h-14 flex items-center justify-between text-bone">
          <div className="flex items-center gap-3">
            <div className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
            <div className="font-display italic">Salon de conversation</div>
            <div className="text-xs text-bone/60 uppercase tracking-widest">{room?.level} · {room?.duration_min}m planifié</div>
          </div>
          <div className="font-mono-lite text-sm">{fmt(timer)}</div>
        </div>
      </div>

      <div className="max-w-[1360px] mx-auto px-6 md:px-10 py-8 grid grid-cols-1 lg:grid-cols-4 gap-6">
        {/* Video grid */}
        <div className="lg:col-span-3">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4" data-testid="video-grid">
            <VideoTile refEl={remoteRef} label={peerName || 'En attente d\'un partenaire…'} muted={false} isRemote />
            <VideoTile refEl={localRef} label={`${user?.name} (Vous)`} muted={true} />
          </div>

          {/* Controls */}
          <div className="mt-6 flex items-center justify-center gap-3">
            <ControlBtn onClick={toggleMic} active={micOn} testId="ctrl-mic">
              {micOn ? <Mic className="h-5 w-5" /> : <MicOff className="h-5 w-5" />}
            </ControlBtn>
            <ControlBtn onClick={toggleCam} active={camOn} testId="ctrl-cam">
              {camOn ? <Video className="h-5 w-5" /> : <VideoOff className="h-5 w-5" />}
            </ControlBtn>
            <ControlBtn onClick={() => setChatOpen(v => !v)} active={chatOpen} testId="ctrl-chat">
              <MessageSquare className="h-5 w-5" />
            </ControlBtn>
            <Button onClick={leave} className="rounded-full bg-bordeaux hover:bg-bordeaux-dark h-12 px-6 text-white" data-testid="leave-room-btn">
              <PhoneOff className="h-4 w-4 mr-1.5" /> Terminer
            </Button>
          </div>
        </div>

        {/* Side panel */}
        <aside className="space-y-4">
          {room?.topic && (
            <div className="rounded-2xl border border-white/10 bg-white/5 p-5">
              <div className="text-xs uppercase tracking-widest text-warm">Sujet</div>
              <div className="font-display text-xl mt-1 italic">« {room.topic} »</div>
            </div>
          )}

          <div className="rounded-2xl border border-white/10 bg-white/5 p-5">
            <div className="flex items-center justify-between">
              <div className="text-xs uppercase tracking-widest text-warm">Idées de conversation</div>
              <button
                onClick={fetchAiPrompt}
                disabled={promptLoading}
                className="text-[11px] uppercase tracking-widest text-warm hover:text-warm/70 disabled:opacity-50 inline-flex items-center gap-1"
                data-testid="regen-prompt-btn"
              >
                {promptLoading ? '…' : 'IA · Nouvelle'}
              </button>
            </div>
            {prompts.length > 0 && (
              <div className="mt-3 text-lg font-display italic border-l-2 border-warm/70 pl-3 leading-snug">
                « {prompts[0]} »
              </div>
            )}
            {followups.length > 0 && (
              <ul className="mt-3 space-y-2 text-sm text-bone/80">
                {followups.map((f, i) => (
                  <li key={i} className="pl-3 border-l border-white/10 italic">↳ {f}</li>
                ))}
              </ul>
            )}
            {prompts.length === 0 && (
              <div className="mt-3 text-bone/50 italic text-sm">Chargement…</div>
            )}
          </div>

          {chatOpen && (
            <div className="rounded-2xl border border-white/10 bg-white/5 p-4 flex flex-col h-[380px]" data-testid="chat-panel">
              <div className="text-xs uppercase tracking-widest text-warm mb-2">Chat texte</div>
              <div className="flex-1 overflow-y-auto space-y-2 pr-1">
                {chat.map((m, i) => (
                  <div key={i} className={`text-sm ${m.me ? 'text-warm' : 'text-bone'}`}>
                    <span className="opacity-60 mr-2">{m.from}:</span>{m.text}
                  </div>
                ))}
              </div>
              <div className="mt-2 flex gap-2">
                <input
                  className="flex-1 rounded-full bg-white/10 border border-white/10 px-3 py-2 text-sm outline-none focus:border-warm/60"
                  value={chatText}
                  onChange={e => setChatText(e.target.value)}
                  onKeyDown={e => e.key === 'Enter' && sendChat()}
                  placeholder="Écrivez en français…"
                  data-testid="chat-input"
                />
                <button onClick={sendChat} className="rounded-full bg-warm h-9 w-9 grid place-items-center text-slate" data-testid="chat-send-btn"><Send className="h-4 w-4" /></button>
              </div>
            </div>
          )}
        </aside>
      </div>
    </div>
  );
}

function VideoTile({ refEl, label, muted, isRemote }) {
  return (
    <div className="relative aspect-video rounded-2xl overflow-hidden bg-black/60 border border-white/10">
      <video ref={refEl} autoPlay playsInline muted={muted} className="w-full h-full object-cover" />
      {isRemote && (
        <div className="absolute inset-0 grid place-items-center pointer-events-none">
          <div className="font-display italic text-bone/40 text-2xl text-center px-6">{label}</div>
        </div>
      )}
      <div className="absolute bottom-3 left-3 text-xs bg-black/60 px-2.5 py-1 rounded-full">{label}</div>
    </div>
  );
}

function ControlBtn({ children, onClick, active, testId }) {
  return (
    <button onClick={onClick} data-testid={testId}
      className={`h-12 w-12 rounded-full grid place-items-center border transition-colors ${active ? 'bg-white/10 border-white/20 hover:bg-white/15' : 'bg-bordeaux hover:bg-bordeaux-dark border-transparent'}`}>
      {children}
    </button>
  );
}

function defaultPrompts(topic) {
  return [
    `Quel est votre premier souvenir lié à ${topic} ?`,
    `Comment cela se passe-t-il dans votre pays ?`,
    `Y a-t-il un mot en français qui vous plaît particulièrement à ce sujet ?`,
  ];
}
