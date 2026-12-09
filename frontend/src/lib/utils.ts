import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatMoney(amount: number, currency: string = "INR"): string {
  try {
    return new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency,
      maximumFractionDigits: 0,
    }).format(amount);
  } catch {
    return `${currency} ${amount.toLocaleString()}`;
  }
}

export function formatEvidenceLabel(status: string): string {
  const map: Record<string, string> = {
    USER_PROVIDED: "User Provided",
    AI_ESTIMATED: "AI Estimated",
    SYSTEM_CALCULATED: "System Calculated",
    EXTERNALLY_VERIFIED: "Externally Verified",
    UNVERIFIED: "Unverified",
    REQUIRES_CONFIRMATION: "Requires Confirmation",
  };
  return map[status] || status;
}
