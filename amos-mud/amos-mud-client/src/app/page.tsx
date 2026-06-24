"use client";

import { useEffect, useRef, useState, KeyboardEvent } from "react";

export default function MudClient() {
  const [messages, setMessages] = useState<{ id: number, text: string, type: 'in' | 'out' | 'sys' }[]>([]);
  const [input, setInput] = useState("");
  const [isConnected, setIsConnected] = useState(false);
  const [health, setHealth] = useState<number | null>(null);
  const [maxHealth, setMaxHealth] = useState<number>(100);
  const wsRef = useRef<WebSocket | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const nextId = useRef(0);

  const addMessage = (text: string, type: 'in' | 'out' | 'sys') => {
    setMessages(prev => [...prev, { id: nextId.current++, text, type }]);
  };

  useEffect(() => {
    // Scroll to bottom when messages change
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    // Connect to Evennia WebSocket
    const connectWS = () => {
      const wsUrl = "wss://mud.example.com/ws";
      addMessage(`Connecting to ${wsUrl}...`, 'sys');
      const ws = new WebSocket(wsUrl, ["v1.evennia.com"]);

      ws.onopen = () => {
        setIsConnected(true);
        addMessage("Connection established. Welcome to Amos-MUD.", 'sys');
      };

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          // Evennia protocol: [cmdname, [args], {kwargs}]
          if (Array.isArray(data) && data.length >= 2) {
            const cmd = data[0];
            const args = data[1];
            if (cmd === "text" && args.length > 0) {
              // The text usually contains Evennia's ANSI or MXP codes which need parsing.
              // For now, we will strip basic ANSI or just render it. 
              // Evennia can be configured to send raw text or HTML. 
              // Let's strip standard ANSI for this prototype to keep it clean.
              let text = args[0] as string;
              addMessage(text, 'in');
            } else if (cmd === "update_health") {
              // OOB Health Update: Evennia might pack kwargs as nested arrays
              const hpArgs = Array.isArray(args[0]) ? args[0] : args;
              if (hpArgs.length >= 2) {
                setHealth(hpArgs[0] as number);
                setMaxHealth(hpArgs[1] as number);
              }
            }
          }
        } catch (e) {
          addMessage(event.data, 'in');
        }
      };

      ws.onclose = () => {
        setIsConnected(false);
        addMessage("Connection lost. Reconnecting in 5 seconds...", 'sys');
        setTimeout(connectWS, 5000);
      };

      ws.onerror = (err) => {
        console.error("WebSocket error", err);
      };

      wsRef.current = ws;
    };

    connectWS();

    return () => {
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, []);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || !isConnected || !wsRef.current) return;
    
    // Echo locally
    addMessage(`> ${input}`, 'out');
    
    // Send to Evennia: ["text", ["command"], {}]
    wsRef.current.send(JSON.stringify(["text", [input], {}]));
    setInput("");
  };

  return (
    <div className="min-h-screen bg-[#0a0f14] text-[#a0c0d0] font-mono selection:bg-[#00f0ff] selection:text-black flex flex-col p-4 md:p-8 relative overflow-hidden">
      {/* Subtle scanline overlay */}
      <div className="pointer-events-none fixed inset-0 opacity-[0.03] bg-[linear-gradient(rgba(18,16,16,0)_50%,rgba(0,0,0,0.25)_50%),linear-gradient(90deg,rgba(255,0,0,0.06),rgba(0,255,0,0.02),rgba(0,0,255,0.06))] bg-[length:100%_4px,3px_100%] z-50"></div>
      
      <header className="flex justify-between items-end mb-6 border-b border-[#1a2b3c] pb-4">
        <div>
          <h1 className="text-3xl font-bold tracking-widest text-[#00f0ff] uppercase drop-shadow-[0_0_8px_rgba(0,240,255,0.5)]">Amos-MUD</h1>
          <p className="text-sm text-[#ffaa00] mt-1 opacity-80">v1.0.0 // Unified Storage Access Protocol</p>
        </div>
        <div className="flex gap-4 text-sm uppercase tracking-wider text-[#4a6b8c]">
          <span className={isConnected ? "text-[#00ffaa] drop-shadow-[0_0_5px_rgba(0,255,170,0.5)]" : "text-red-500"}>
            {isConnected ? "ONLINE" : "OFFLINE"}
          </span>
          <span className="hidden md:inline hover:text-[#00f0ff] cursor-pointer transition-colors">Menu</span>
          <span className="hidden md:inline hover:text-[#00f0ff] cursor-pointer transition-colors">Settings</span>
        </div>
      </header>

      <main className="flex-grow flex flex-col lg:flex-row gap-6 h-[calc(100vh-140px)]">
        
        {/* Main Terminal Area */}
        <section className="flex-grow flex flex-col border border-[#1a2b3c] bg-[#05080a]/80 backdrop-blur-sm rounded-lg overflow-hidden shadow-[0_0_20px_rgba(0,240,255,0.05)] relative">
          <div className="bg-[#0c141c] px-4 py-2 text-xs text-[#4a6b8c] border-b border-[#1a2b3c] flex justify-between">
            <span>TERMINAL</span>
            <span className="flex gap-2"><span>_</span><span>□</span><span>×</span></span>
          </div>
          
          <div className="flex-grow overflow-y-auto p-6 flex flex-col gap-3 custom-scrollbar">
            {messages.map((m) => (
              <div key={m.id} className={`whitespace-pre-wrap ${m.type === 'sys' ? 'text-[#ffaa00] opacity-80' : m.type === 'out' ? 'text-[#00f0ff]' : 'text-gray-300'}`}>
                {m.type === 'in' ? (
                  <div dangerouslySetInnerHTML={{ __html: m.text }} />
                ) : (
                  m.text
                )}
              </div>
            ))}
            <div ref={messagesEndRef} />
          </div>

          <div className="p-4 border-t border-[#1a2b3c] bg-[#080d12]">
            <form onSubmit={handleSubmit} className="flex relative">
              <span className="absolute left-4 top-1/2 -translate-y-1/2 text-[#ffaa00] font-bold">&gt;</span>
              <input 
                type="text" 
                value={input}
                onChange={e => setInput(e.target.value)}
                autoFocus
                className="w-full bg-transparent border border-[#ffaa00]/30 rounded px-10 py-3 text-[#ffaa00] focus:outline-none focus:border-[#ffaa00] focus:shadow-[0_0_10px_rgba(255,170,0,0.2)] transition-all"
                placeholder="Enter command..."
              />
            </form>
          </div>
        </section>

        {/* Sidebar */}
        <aside className="w-full lg:w-80 flex flex-col gap-6 flex-shrink-0">
          <div className="border border-[#1a2b3c] rounded-lg bg-[#05080a]/80 p-5 shadow-[0_0_20px_rgba(0,240,255,0.05)]">
            <h3 className="text-[#00f0ff] uppercase tracking-wider text-sm mb-4 border-b border-[#1a2b3c] pb-2">Navigation & Info</h3>
            
            <div className="mb-6">
              <h4 className="text-[#ffaa00] text-xs uppercase tracking-widest mb-3">Context Exits</h4>
              <div className="flex flex-col gap-2">
                {/* Placeholder exits to show styling until we parse them from MUD data */}
                <button className="text-left border border-[#00f0ff]/30 hover:border-[#00f0ff] hover:bg-[#00f0ff]/10 rounded px-4 py-3 transition-all flex justify-between items-center group">
                  <div>
                    <div className="text-[#00f0ff] text-sm">home</div>
                    <div className="text-xs text-gray-500 group-hover:text-gray-400 transition-colors">Directory</div>
                  </div>
                  <span className="text-[#00f0ff]/50 group-hover:text-[#00f0ff]">&gt;</span>
                </button>
                <button className="text-left border border-[#00f0ff]/30 hover:border-[#00f0ff] hover:bg-[#00f0ff]/10 rounded px-4 py-3 transition-all flex justify-between items-center group">
                  <div>
                    <div className="text-[#00f0ff] text-sm">storage</div>
                    <div className="text-xs text-gray-500 group-hover:text-gray-400 transition-colors">Directory</div>
                  </div>
                  <span className="text-[#00f0ff]/50 group-hover:text-[#00f0ff]">&gt;</span>
                </button>
              </div>
            </div>

            {health !== null && (
              <div className="mb-6">
                <h4 className="text-[#ffaa00] text-xs uppercase tracking-widest mb-3 flex justify-between">
                  <span>Structural Integrity</span>
                  <span className="text-[#00f0ff]">{health} / {maxHealth}</span>
                </h4>
                <div className="h-4 bg-[#080d12] border border-[#1a2b3c] rounded overflow-hidden relative shadow-[inset_0_0_10px_rgba(0,0,0,0.8)]">
                  <div 
                    className="absolute top-0 left-0 h-full bg-[linear-gradient(90deg,#0055ff,#00f0ff)] transition-all duration-500 ease-out"
                    style={{ width: `${Math.max(0, Math.min(100, (health / maxHealth) * 100))}%` }}
                  >
                    <div className="absolute inset-0 bg-[linear-gradient(90deg,rgba(255,255,255,0)_0%,rgba(255,255,255,0.3)_50%,rgba(255,255,255,0)_100%)] animate-[shimmer_2s_infinite]"></div>
                  </div>
                </div>
              </div>
            )}

            <div>
              <h4 className="text-[#ffaa00] text-xs uppercase tracking-widest mb-3">System Status</h4>
              <div className="flex flex-col gap-2 text-sm text-gray-400">
                <div className="flex justify-between">
                  <span>Memex Link:</span>
                  <span className="text-[#00ffaa]">Active</span>
                </div>
                <div className="flex justify-between">
                  <span>Host:</span>
                  <span>debian-server</span>
                </div>
              </div>
            </div>
          </div>
        </aside>

      </main>
      
      <style dangerouslySetInnerHTML={{__html: `
        .custom-scrollbar::-webkit-scrollbar {
          width: 8px;
        }
        .custom-scrollbar::-webkit-scrollbar-track {
          background: #080d12;
          border-left: 1px solid #1a2b3c;
        }
        .custom-scrollbar::-webkit-scrollbar-thumb {
          background: #1a2b3c;
          border-radius: 4px;
        }
        .custom-scrollbar::-webkit-scrollbar-thumb:hover {
          background: #2a3b4c;
        }
      `}} />
    </div>
  );
}
