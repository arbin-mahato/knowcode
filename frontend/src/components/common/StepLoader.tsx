"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, CircleDashed, Loader2 } from "lucide-react";

interface Step {
  id: string;
  label: string;
  subtext?: string;
}

interface StepLoaderProps {
  steps?: Step[];
  currentStepIndex?: number;
  title?: string;
  autoProgress?: boolean;
}

const DEFAULT_STEPS: Step[] = [
  { id: "1", label: "Understanding question", subtext: "Parsing intent and target symbol context" },
  { id: "2", label: "Finding code", subtext: "Locating symbol definition and source lines" },
  { id: "3", label: "Searching history", subtext: "Scanning commit logs and chronological revisions" },
  { id: "4", label: "Finding commits & diffs", subtext: "Analyzing line-range modifications and patches" },
  { id: "5", label: "Finding pull requests & issues", subtext: "Connecting provenance graph relationships" },
  { id: "6", label: "Checking reviews & tests", subtext: "Reading reviewer discussions and test specs" },
  { id: "7", label: "Generating grounded answer", subtext: "Synthesizing answer strictly from verified evidence" },
];

export function StepLoader({
  steps = DEFAULT_STEPS,
  currentStepIndex: controlledIndex,
  title = "Investigating Repository",
  autoProgress = true,
}: StepLoaderProps) {
  const [activeStep, setActiveStep] = useState(controlledIndex ?? 0);

  useEffect(() => {
    if (controlledIndex !== undefined) {
      setActiveStep(controlledIndex);
      return;
    }

    if (!autoProgress) return;

    const interval = setInterval(() => {
      setActiveStep((prev) => (prev < steps.length - 1 ? prev + 1 : prev));
    }, 1200);

    return () => clearInterval(interval);
  }, [controlledIndex, autoProgress, steps.length]);

  return (
    <div className="w-full max-w-xl mx-auto p-6 bg-white border border-[#E8DECF] rounded-xl shadow-sm">
      <div className="flex items-center space-x-3 pb-4 mb-4 border-b border-[#E8DECF]">
        <div className="w-7 h-7 rounded-full bg-[#111111] text-white flex items-center justify-center font-mono text-xs">
          KC
        </div>
        <div>
          <h3 className="text-sm font-semibold text-[#111111]">{title}</h3>
          <p className="text-xs text-[#6B665F]">
            Step {activeStep + 1} of {steps.length} — Evidence-first retrieval
          </p>
        </div>
      </div>

      <div className="space-y-3">
        {steps.map((step, idx) => {
          const isDone = idx < activeStep;
          const isCurrent = idx === activeStep;

          return (
            <div
              key={step.id}
              className={`flex items-start space-x-3 p-2.5 rounded-lg transition-colors ${
                isCurrent
                  ? "bg-[#F5EFE4] border border-[#E8DECF]"
                  : isDone
                  ? "opacity-80"
                  : "opacity-40"
              }`}
            >
              <div className="mt-0.5">
                {isDone ? (
                  <CheckCircle2 className="w-4 h-4 text-[#111111]" />
                ) : isCurrent ? (
                  <Loader2 className="w-4 h-4 text-[#111111] animate-spin" />
                ) : (
                  <CircleDashed className="w-4 h-4 text-[#6B665F]" />
                )}
              </div>
              <div className="flex-1">
                <div className="flex items-center justify-between">
                  <p
                    className={`text-xs font-medium ${
                      isCurrent ? "text-[#111111] font-semibold" : "text-[#111111]"
                    }`}
                  >
                    {step.label}
                  </p>
                  {isCurrent && (
                    <span className="text-[10px] uppercase font-mono tracking-wider text-[#6B665F]">
                      In progress
                    </span>
                  )}
                  {isDone && (
                    <span className="text-[10px] uppercase font-mono tracking-wider text-[#111111]">
                      Verified
                    </span>
                  )}
                </div>
                {step.subtext && (
                  <p className="text-[11px] text-[#6B665F] mt-0.5 leading-tight">
                    {step.subtext}
                  </p>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
