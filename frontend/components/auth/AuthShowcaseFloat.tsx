"use client";

import type { ReactNode } from "react";
import { LazyMotion, domAnimation, m, useReducedMotion } from "motion/react";

interface AuthShowcaseFloatProps {
  children: ReactNode;
  className?: string;
}

export function AuthShowcaseFloat({ children, className }: AuthShowcaseFloatProps) {
  const prefersReducedMotion = useReducedMotion();

  return (
    <LazyMotion features={domAnimation} strict>
      <m.div
        className={className}
        initial={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 10 }}
        animate={
          prefersReducedMotion
            ? { opacity: 1 }
            : {
                opacity: 1,
                y: [0, -6, 0],
              }
        }
        transition={
          prefersReducedMotion
            ? { duration: 0.25 }
            : {
                opacity: { duration: 0.28, ease: "easeOut" },
                y: {
                  duration: 6,
                  repeat: Infinity,
                  repeatType: "mirror",
                  ease: "easeInOut",
                },
              }
        }
      >
        {children}
      </m.div>
    </LazyMotion>
  );
}
