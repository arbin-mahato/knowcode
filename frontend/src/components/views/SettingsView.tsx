"use client";

import React, { useState } from "react";
import {
  Check,
  Database,
  Key,
  RotateCcw,
  Save,
  Server,
  Sparkles,
} from "lucide-react";

export function SettingsView() {
  const [model, setModel] = useState("openai/gpt-oss-20b");
  const [apiKey, setApiKey] = useState("");
  const [backendUrl, setBackendUrl] = useState("http://localhost:8000/api");
  const [saved, setSaved] = useState(false);

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
  };

  return (
    <div className="max-w-4xl mx-auto px-4 py-8 space-y-8">
      <div>
        <h1 className="text-xl font-bold text-[#111111] tracking-tight">
          System & Engine Settings
        </h1>
        <p className="text-xs text-[#6B665F]">
          Configure Groq inference models, API connections, and retrieval cache parameters.
        </p>
      </div>

      <form onSubmit={handleSave} className="space-y-6">
        {/* Groq Model Configuration */}
        <div className="bg-white border border-[#E8DECF] rounded-2xl p-6 shadow-sm space-y-4">
          <div className="flex items-center space-x-2.5 pb-3 border-b border-[#E8DECF]">
            <Sparkles className="w-4 h-4 text-[#111111]" />
            <h2 className="text-sm font-semibold text-[#111111]">
              AI Reasoning Engine (Groq)
            </h2>
          </div>

          <div>
            <label className="block text-xs font-mono uppercase text-[#6B665F] tracking-wider mb-1.5">
              Groq Model
            </label>
            <input
              type="text"
              value={model}
              onChange={(e) => setModel(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl border border-[#E8DECF] bg-[#FAF6EE] text-xs md:text-sm font-mono text-[#111111] outline-none focus:border-[#111111]"
            />
            <p className="text-[11px] text-[#6B665F] mt-1 font-mono">
              Default: openai/gpt-oss-20b (Configurable for Llama 3, Mixtral, etc.)
            </p>
          </div>

          <div>
            <label className="block text-xs font-mono uppercase text-[#6B665F] tracking-wider mb-1.5">
              Groq API Key
            </label>
            <div className="flex items-center px-3.5 py-2 rounded-xl border border-[#E8DECF] bg-[#FAF6EE]">
              <Key className="w-3.5 h-3.5 text-[#6B665F] mr-2 shrink-0" />
              <input
                type="password"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder="gsk_••••••••••••••••••••••••••••"
                className="w-full bg-transparent border-none outline-none text-xs font-mono text-[#111111] placeholder:text-[#6B665F]"
              />
            </div>
            <p className="text-[11px] text-[#6B665F] mt-1 leading-relaxed">
              Used strictly for grounded summarization over retrieved evidence. Never used as primary source of truth.
            </p>
          </div>
        </div>

        {/* Backend & Database Connection */}
        <div className="bg-white border border-[#E8DECF] rounded-2xl p-6 shadow-sm space-y-4">
          <div className="flex items-center space-x-2.5 pb-3 border-b border-[#E8DECF]">
            <Server className="w-4 h-4 text-[#111111]" />
            <h2 className="text-sm font-semibold text-[#111111]">
              Backend Monolith Endpoint
            </h2>
          </div>

          <div>
            <label className="block text-xs font-mono uppercase text-[#6B665F] tracking-wider mb-1.5">
              FastAPI Base URL
            </label>
            <input
              type="text"
              value={backendUrl}
              onChange={(e) => setBackendUrl(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl border border-[#E8DECF] bg-[#FAF6EE] text-xs md:text-sm font-mono text-[#111111] outline-none focus:border-[#111111]"
            />
          </div>
        </div>

        {/* Cache & Diagnostics */}
        <div className="bg-white border border-[#E8DECF] rounded-2xl p-6 shadow-sm space-y-4">
          <div className="flex items-center space-x-2.5 pb-3 border-b border-[#E8DECF]">
            <Database className="w-4 h-4 text-[#111111]" />
            <h2 className="text-sm font-semibold text-[#111111]">
              Memory & Retrieval Cache
            </h2>
          </div>

          <p className="text-xs text-[#6B665F] leading-relaxed">
            Repeated deterministic questions are cached to optimize latency and eliminate redundant LLM token expenditures.
          </p>

          <button
            type="button"
            onClick={() => alert("Investigation memory cache cleared.")}
            className="flex items-center space-x-1.5 px-3.5 py-2 bg-white hover:bg-[#F5EFE4] text-[#111111] border border-[#E8DECF] text-xs font-medium rounded-xl transition-colors"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            <span>Flush Investigation Cache</span>
          </button>
        </div>

        <div className="flex items-center justify-end space-x-3">
          <button
            type="submit"
            className="flex items-center space-x-2 px-6 py-2.5 bg-[#111111] hover:bg-black text-white text-xs font-medium rounded-xl transition-colors shadow-sm"
          >
            {saved ? <Check className="w-4 h-4 text-white" /> : <Save className="w-4 h-4" />}
            <span>{saved ? "Settings Saved" : "Save Changes"}</span>
          </button>
        </div>
      </form>
    </div>
  );
}
