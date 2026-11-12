"use client";

import { useId, useState } from "react";
import { Icon } from "./ui-icon";

export function FaqItem({ question, answer }: { question: string; answer: string }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  return <div className="faq-item">
    <h3 className="faq-question"><button type="button" aria-expanded={open} aria-controls={id} onClick={() => setOpen(!open)}>{question}<Icon name="plus" /></button></h3>
    <div id={id} className="faq-answer" data-open={open} aria-hidden={!open} inert={!open}>
      <div className="faq-answer-inner"><p>{answer}</p></div>
    </div>
  </div>;
}
