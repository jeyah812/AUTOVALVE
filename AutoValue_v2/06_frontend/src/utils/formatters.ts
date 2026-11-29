import type {
  AssessmentState,
  CarDDDamageClass,
  DefectSeverity,
  HumanReviewStatus,
  VehicleView,
} from "../api/types";

export const MAX_IMAGE_BYTES = 15 * 1024 * 1024;

const ACCEPTED_TYPES: Record<string, string[]> = {
  "image/jpeg": [".jpg", ".jpeg"],
  "image/png": [".png"],
  "image/webp": [".webp"],
};

export function formatInr(amount: number | null | undefined): string {
  if (amount === null || amount === undefined || !Number.isFinite(amount)) {
    return "Unavailable";
  }
  const hasDecimals = Math.abs(amount % 1) >= 0.005;
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: hasDecimals ? 2 : 0,
    maximumFractionDigits: hasDecimals ? 2 : 0,
  }).format(amount);
}

export function formatNumber(value: number | null | undefined, digits = 0): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return "—";
  }
  return new Intl.NumberFormat("en-IN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value);
}

export function formatViewLabel(view: VehicleView): string {
  switch (view) {
    case "front":
      return "Front View";
    case "rear":
      return "Rear View";
    case "side_left":
      return "Left Side";
    case "side_right":
      return "Right Side";
    case "engine_bay":
      return "Engine Bay";
    case "interior":
      return "Interior";
    case "unspecified":
      return "Additional View";
  }
}

export function formatDamageClassLabel(cls: CarDDDamageClass): string {
  switch (cls) {
    case "dent":
      return "Dent";
    case "scratch":
      return "Scratch";
    case "crack":
      return "Crack";
    case "glass_shatter":
      return "Glass Shatter";
    case "lamp_broken":
      return "Lamp Broken";
    case "tire_flat":
      return "Tire Flat";
  }
}

export function formatSeverityLabel(sev: DefectSeverity): string {
  return sev.charAt(0).toUpperCase() + sev.slice(1);
}

export function getSeverityBadgeClasses(sev: DefectSeverity): string {
  switch (sev) {
    case "minor":
      return "bg-amber-50 text-amber-800 border-amber-200";
    case "moderate":
      return "bg-orange-50 text-orange-800 border-orange-200";
    case "severe":
      return "bg-rose-50 text-rose-800 border-rose-200";
  }
}

export function getAssessmentStateMeta(state: AssessmentState): {
  label: string;
  classes: string;
} {
  switch (state) {
    case "DEFECTS_CONFIRMED":
      return {
        label: "Defects Confirmed",
        classes: "bg-amber-50 text-amber-800 border-amber-200",
      };
    case "ALL_DEFECTS_REJECTED":
      return {
        label: "All Candidate Defects Rejected",
        classes: "bg-emerald-50 text-emerald-800 border-emerald-200",
      };
    case "ZERO_DETECTIONS_LOGGED":
      return {
        label: "Zero Detections Logged",
        classes: "bg-emerald-50 text-emerald-800 border-emerald-200",
      };
    case "DEFECTS_AWAITING_REVIEW":
      return {
        label: "Detections Awaiting Review",
        classes: "bg-blue-50 text-blue-800 border-blue-200",
      };
    case "PERCEPTION_UNAVAILABLE":
      return {
        label: "Perception Unavailable (Manual Review Mode)",
        classes: "bg-amber-50 text-amber-800 border-amber-200",
      };
    case "NO_IMAGES_PROVIDED":
      return {
        label: "No Images Provided (Manual Inspection)",
        classes: "bg-slate-100 text-slate-700 border-slate-200",
      };
  }
}

export function getReviewStatusMeta(status: HumanReviewStatus): {
  label: string;
  classes: string;
} {
  switch (status) {
    case "REVIEW_COMPLETED":
      return {
        label: "Review Completed",
        classes: "bg-emerald-50 text-emerald-800 border-emerald-200",
      };
    case "REVIEW_IN_PROGRESS":
      return {
        label: "Review In Progress",
        classes: "bg-blue-50 text-blue-800 border-blue-200",
      };
    case "PENDING_REVIEW":
      return {
        label: "Pending Human Review",
        classes: "bg-amber-50 text-amber-800 border-amber-200",
      };
  }
}

export function validateImageClientSide(file: File): string | null {
  if (!file || file.size === 0) {
    return `"${file?.name || "File"}" is empty.`;
  }
  if (file.size > MAX_IMAGE_BYTES) {
    return `"${file.name}" exceeds the 15 MiB limit (${(file.size / (1024 * 1024)).toFixed(1)} MiB).`;
  }
  const lowerName = file.name.toLowerCase();
  const extIndex = lowerName.lastIndexOf(".");
  const ext = extIndex >= 0 ? lowerName.slice(extIndex) : "";
  const allowedExts = ACCEPTED_TYPES[file.type.toLowerCase()];
  if (!allowedExts) {
    return `"${file.name}" has unsupported format "${file.type || "unknown"}". Use JPEG, PNG, or WebP.`;
  }
  if (!allowedExts.includes(ext)) {
    return `"${file.name}" extension (${ext || "missing"}) does not match MIME type ${file.type}.`;
  }
  return null;
}
