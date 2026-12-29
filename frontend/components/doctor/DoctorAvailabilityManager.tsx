"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import {
  createMyDoctorSlot,
  deleteMyDoctorSlot,
  listMyDoctorSlots,
  updateMyDoctorSlot,
  type DoctorAvailabilitySlot,
} from "@/lib/api/doctors";
import { DoctorShell } from "./DoctorShell";
import styles from "./DoctorShell.module.css";

const MIN_SLOT_DURATION_MS = 45 * 60 * 1000;

function getTodayLocalDate(): string {
  const now = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

function getCurrentLocalTime(): string {
  const now = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${pad(now.getHours())}:${pad(now.getMinutes())}`;
}

function formatDurationBadge(slotStart: string, slotEnd: string): string | null {
  const startMs = Date.parse(slotStart);
  const endMs = Date.parse(slotEnd);
  if (Number.isNaN(startMs) || Number.isNaN(endMs) || endMs <= startMs) {
    return null;
  }
  const totalMinutes = Math.round((endMs - startMs) / 60000);
  const hours = Math.floor(totalMinutes / 60);
  const minutes = totalMinutes % 60;
  if (hours === 0) return `${minutes} min`;
  if (minutes === 0) return `${hours} hr`;
  return `${hours} hr ${minutes} min`;
}

function formatSlotRange(slotStart: string, slotEnd: string): {
  dateLabel: string;
  timeLabel: string;
} {
  const start = new Date(slotStart);
  const end = new Date(slotEnd);
  if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime())) {
    return { dateLabel: slotStart, timeLabel: slotEnd };
  }

  return {
    dateLabel: start.toLocaleDateString(undefined, {
      weekday: "short",
      month: "short",
      day: "numeric",
      year: "numeric",
    }),
    timeLabel: `${start.toLocaleTimeString(undefined, {
      hour: "2-digit",
      minute: "2-digit",
    })} – ${end.toLocaleTimeString(undefined, {
      hour: "2-digit",
      minute: "2-digit",
    })}`,
  };
}

function toLocalDateAndTimes(slotStart: string, slotEnd: string): {
  date: string;
  startTime: string;
  endTime: string;
} {
  const start = new Date(slotStart);
  const end = new Date(slotEnd);
  if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime())) {
    return { date: "", startTime: "", endTime: "" };
  }
  const pad = (n: number) => String(n).padStart(2, "0");
  return {
    date: `${start.getFullYear()}-${pad(start.getMonth() + 1)}-${pad(start.getDate())}`,
    startTime: `${pad(start.getHours())}:${pad(start.getMinutes())}`,
    endTime: `${pad(end.getHours())}:${pad(end.getMinutes())}`,
  };
}

function buildIsoRange(
  date: string,
  startTime: string,
  endTime: string
): { ok: true; slot_start: string; slot_end: string } | { ok: false; message: string } {
  if (!date || !startTime || !endTime) {
    return {
      ok: false,
      message: "Select a date, start time, and end time.",
    };
  }

  const start = new Date(`${date}T${startTime}`);
  const end = new Date(`${date}T${endTime}`);
  if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime())) {
    return {
      ok: false,
      message: "Enter valid date and time values.",
    };
  }

  if (end <= start) {
    return {
      ok: false,
      message: "End time must be after start time.",
    };
  }

  if (start.getTime() <= Date.now()) {
    return {
      ok: false,
      message: "Start time must be in the future.",
    };
  }

  if (end.getTime() - start.getTime() < MIN_SLOT_DURATION_MS) {
    return {
      ok: false,
      message: "Each availability slot must be at least 45 minutes long.",
    };
  }

  return {
    ok: true,
    slot_start: start.toISOString(),
    slot_end: end.toISOString(),
  };
}

function sortSlots(items: DoctorAvailabilitySlot[]): DoctorAvailabilitySlot[] {
  return [...items].sort((a, b) => {
    const diff = Date.parse(a.slot_start) - Date.parse(b.slot_start);
    return diff !== 0 ? diff : (a.id ?? 0) - (b.id ?? 0);
  });
}

export function DoctorAvailabilityManager() {
  const router = useRouter();

  const [slots, setSlots] = useState<DoctorAvailabilitySlot[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [addDate, setAddDate] = useState("");
  const [addStartTime, setAddStartTime] = useState("");
  const [addEndTime, setAddEndTime] = useState("");
  const [adding, setAdding] = useState(false);

  const [editingSlotId, setEditingSlotId] = useState<number | null>(null);
  const [editDate, setEditDate] = useState("");
  const [editStartTime, setEditStartTime] = useState("");
  const [editEndTime, setEditEndTime] = useState("");
  const [savingEdit, setSavingEdit] = useState(false);

  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  const [actionError, setActionError] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);
  const [nowMs, setNowMs] = useState(() => Date.now());

  const todayDate = getTodayLocalDate();
  const currentTime = getCurrentLocalTime();

  const fetchSlots = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    const result = await listMyDoctorSlots();
    if (result.ok) {
      setSlots(sortSlots(result.slots));
      setLoading(false);
      return;
    }
    if (result.unauthenticated) {
      router.replace("/login?reason=expired");
      return;
    }
    setLoadError(result.error.message);
    setLoading(false);
  }, [router]);

  useEffect(() => {
    let active = true;
    void listMyDoctorSlots().then((result) => {
      if (!active) return;
      if (result.ok) {
        setSlots(sortSlots(result.slots));
        setLoading(false);
        return;
      }
      if (result.unauthenticated) {
        router.replace("/login?reason=expired");
        return;
      }
      setLoadError(result.error.message);
      setLoading(false);
    });
    return () => {
      active = false;
    };
  }, [router]);

  async function handleAddSlot(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (adding) return;

    setActionError(null);
    setActionSuccess(null);

    const parsed = buildIsoRange(addDate, addStartTime, addEndTime);
    if (!parsed.ok) {
      setActionError(parsed.message);
      return;
    }

    setAdding(true);
    const result = await createMyDoctorSlot({
      slot_start: parsed.slot_start,
      slot_end: parsed.slot_end,
    });
    setAdding(false);

    if (!result.ok) {
      if (result.unauthenticated) {
        router.replace("/login?reason=expired");
        return;
      }
      setActionError(result.error.message);
      return;
    }

    setSlots((prev) => sortSlots([...prev, result.slot]));
    setNowMs(Date.now());
    setAddStartTime("");
    setAddEndTime("");
    setActionSuccess("Availability slot added.");
  }

  function startEditing(slot: DoctorAvailabilitySlot) {
    if (typeof slot.id !== "number") return;
    const local = toLocalDateAndTimes(slot.slot_start, slot.slot_end);
    setEditingSlotId(slot.id);
    setEditDate(local.date);
    setEditStartTime(local.startTime);
    setEditEndTime(local.endTime);
    setConfirmDeleteId(null);
    setActionError(null);
    setActionSuccess(null);
  }

  async function handleSaveEdit(slotId: number) {
    if (savingEdit) return;
    setActionError(null);
    setActionSuccess(null);

    const parsed = buildIsoRange(editDate, editStartTime, editEndTime);
    if (!parsed.ok) {
      setActionError(parsed.message);
      return;
    }

    setSavingEdit(true);
    const result = await updateMyDoctorSlot(slotId, {
      slot_start: parsed.slot_start,
      slot_end: parsed.slot_end,
    });
    setSavingEdit(false);

    if (!result.ok) {
      if (result.unauthenticated) {
        router.replace("/login?reason=expired");
        return;
      }
      setActionError(result.error.message);
      return;
    }

    setSlots((prev) =>
      sortSlots(prev.map((item) => (item.id === slotId ? result.slot : item)))
    );
    setEditingSlotId(null);
    setActionSuccess("Availability slot updated.");
  }

  async function handleConfirmDelete(slotId: number) {
    if (deletingId !== null) return;
    setActionError(null);
    setActionSuccess(null);
    setDeletingId(slotId);

    const result = await deleteMyDoctorSlot(slotId);
    setDeletingId(null);

    if (!result.ok) {
      if (result.unauthenticated) {
        router.replace("/login?reason=expired");
        return;
      }
      setActionError(result.error.message);
      return;
    }

    setSlots((prev) => prev.filter((item) => item.id !== slotId));
    setConfirmDeleteId(null);
    setActionSuccess("Availability slot removed.");
  }

  return (
    <DoctorShell breadcrumb="Availability slots">
      <div className={styles.pageHeader}>
        <div>
          <p className={styles.eyebrow}>Doctor workspace · DOC-07</p>
          <h1 className={styles.pageTitle}>Availability slots</h1>
          <p className={styles.pageSubtitle}>
            Add, edit, or remove individual bookable time windows for patients.
          </p>
        </div>
      </div>

      {actionSuccess && (
        <div className={styles.successBanner} role="status" aria-live="polite">
          <span>{actionSuccess}</span>
          <button
            type="button"
            className={styles.bannerDismiss}
            aria-label="Dismiss message"
            onClick={() => setActionSuccess(null)}
          >
            ×
          </button>
        </div>
      )}

      {actionError && (
        <div className={styles.errorAlert} role="alert" aria-live="assertive">
          {actionError}
        </div>
      )}

      <div className={styles.profileGrid}>
        <section className={styles.card} aria-labelledby="add-slot-heading">
          <h2 id="add-slot-heading" className={styles.cardTitle}>
            Add a time slot
          </h2>
          <p className={styles.cardSubtitle}>
            Slots must start in the future and be at least 45 minutes long.
          </p>

          <form onSubmit={handleAddSlot} className={styles.slotComposer} noValidate>
            <div className={styles.field}>
              <label htmlFor="add-slot-date" className={styles.fieldLabel}>
                Date
              </label>
              <input
                id="add-slot-date"
                type="date"
                min={todayDate}
                value={addDate}
                onChange={(e) => setAddDate(e.target.value)}
                className={styles.input}
                disabled={adding}
                required
              />
            </div>

            <div className={styles.formGrid}>
              <div className={styles.field}>
                <label htmlFor="add-slot-start" className={styles.fieldLabel}>
                  Start time
                </label>
                <input
                  id="add-slot-start"
                  type="time"
                  min={addDate === todayDate ? currentTime : undefined}
                  value={addStartTime}
                  onChange={(e) => setAddStartTime(e.target.value)}
                  className={styles.input}
                  disabled={adding}
                  required
                />
              </div>

              <div className={styles.field}>
                <label htmlFor="add-slot-end" className={styles.fieldLabel}>
                  End time
                </label>
                <input
                  id="add-slot-end"
                  type="time"
                  min={addStartTime || undefined}
                  value={addEndTime}
                  onChange={(e) => setAddEndTime(e.target.value)}
                  className={styles.input}
                  disabled={adding}
                  required
                />
              </div>
            </div>

            <p className={styles.slotHelperText}>
              Minimum duration: 45 minutes. Overlapping slots are rejected.
            </p>

            <button
              type="submit"
              className={styles.primaryBtn}
              disabled={adding}
            >
              {adding ? "Adding slot..." : "+ Add availability slot"}
            </button>
          </form>
        </section>

        <section className={styles.card} aria-labelledby="slots-list-heading">
          <div className={styles.cardHeaderRow}>
            <div>
              <h2 id="slots-list-heading" className={styles.cardTitle}>
                Scheduled windows
              </h2>
              <p className={styles.cardSubtitle}>
                Ordered chronologically by start time.
              </p>
            </div>
            <span className={styles.statusActive}>{slots.length} total</span>
          </div>

          {loading ? (
            <div className={styles.slotList} aria-busy="true">
              <div className={styles.skeletonBar} />
              <div className={styles.skeletonBar} />
            </div>
          ) : loadError ? (
            <div className={styles.errorAlert} role="alert" style={{ marginTop: 16 }}>
              <p>{loadError}</p>
              <button
                type="button"
                className={styles.secondaryBtn}
                style={{ marginTop: 10 }}
                onClick={() => void fetchSlots()}
              >
                Retry
              </button>
            </div>
          ) : slots.length === 0 ? (
            <div className={styles.emptySlots}>
              No availability slots scheduled yet. Add your first window on the left.
            </div>
          ) : (
            <ul className={styles.slotList}>
              {slots.map((slot) => {
                const slotId = slot.id;
                const { dateLabel, timeLabel } = formatSlotRange(
                  slot.slot_start,
                  slot.slot_end
                );
                const durationLabel = formatDurationBadge(
                  slot.slot_start,
                  slot.slot_end
                );
                const isUpcoming = Date.parse(slot.slot_start) > nowMs;
                const isEditing = editingSlotId === slotId;
                const isConfirmingDelete = confirmDeleteId === slotId;

                return (
                  <li
                    key={slotId ?? `${slot.slot_start}-${slot.slot_end}`}
                    className={`${styles.slotItem} ${styles.slotItemColumn}`}
                  >
                    <div className={styles.slotItemHeader}>
                      <div className={styles.slotMeta}>
                        <div className={styles.slotTime}>{dateLabel}</div>
                        <div className={styles.slotSub}>{timeLabel}</div>
                        <div className={styles.slotBadges}>
                          {durationLabel && (
                            <span className={styles.durationBadge}>{durationLabel}</span>
                          )}
                          <span
                            className={
                              isUpcoming
                                ? styles.statusUpcomingBadge
                                : styles.statusPastBadge
                            }
                          >
                            {isUpcoming ? "Upcoming" : "Past"}
                          </span>
                        </div>
                      </div>

                      {typeof slotId === "number" && !isEditing && (
                        <div className={styles.slotActions}>
                          <button
                            type="button"
                            className={styles.slotEditBtn}
                            onClick={() => startEditing(slot)}
                            disabled={deletingId === slotId}
                          >
                            Edit
                          </button>

                          {isConfirmingDelete ? (
                            <>
                              <button
                                type="button"
                                className={styles.confirmDeleteBtn}
                                onClick={() => void handleConfirmDelete(slotId)}
                                disabled={deletingId === slotId}
                              >
                                {deletingId === slotId
                                  ? "Removing..."
                                  : "Confirm remove"}
                              </button>
                              <button
                                type="button"
                                className={styles.slotEditBtn}
                                onClick={() => setConfirmDeleteId(null)}
                                disabled={deletingId === slotId}
                              >
                                Cancel
                              </button>
                            </>
                          ) : (
                            <button
                              type="button"
                              className={styles.removeBtn}
                              onClick={() => {
                                setConfirmDeleteId(slotId);
                                setEditingSlotId(null);
                              }}
                            >
                              Remove
                            </button>
                          )}
                        </div>
                      )}
                    </div>

                    {isEditing && typeof slotId === "number" && (
                      <div className={styles.slotComposer} style={{ marginTop: 10 }}>
                        <div className={styles.slotInlineForm}>
                          <div className={styles.field}>
                            <label
                              htmlFor={`edit-date-${slotId}`}
                              className={styles.fieldLabel}
                            >
                              Date
                            </label>
                            <input
                              id={`edit-date-${slotId}`}
                              type="date"
                              min={todayDate}
                              value={editDate}
                              onChange={(e) => setEditDate(e.target.value)}
                              className={styles.input}
                              disabled={savingEdit}
                            />
                          </div>
                          <div className={styles.field}>
                            <label
                              htmlFor={`edit-start-${slotId}`}
                              className={styles.fieldLabel}
                            >
                              Start
                            </label>
                            <input
                              id={`edit-start-${slotId}`}
                              type="time"
                              min={editDate === todayDate ? currentTime : undefined}
                              value={editStartTime}
                              onChange={(e) => setEditStartTime(e.target.value)}
                              className={styles.input}
                              disabled={savingEdit}
                            />
                          </div>
                          <div className={styles.field}>
                            <label
                              htmlFor={`edit-end-${slotId}`}
                              className={styles.fieldLabel}
                            >
                              End
                            </label>
                            <input
                              id={`edit-end-${slotId}`}
                              type="time"
                              min={editStartTime || undefined}
                              value={editEndTime}
                              onChange={(e) => setEditEndTime(e.target.value)}
                              className={styles.input}
                              disabled={savingEdit}
                            />
                          </div>
                        </div>
                        <div className={styles.slotActions}>
                          <button
                            type="button"
                            className={styles.primaryBtn}
                            onClick={() => void handleSaveEdit(slotId)}
                            disabled={savingEdit}
                          >
                            {savingEdit ? "Saving..." : "Save changes"}
                          </button>
                          <button
                            type="button"
                            className={styles.secondaryBtn}
                            onClick={() => setEditingSlotId(null)}
                            disabled={savingEdit}
                          >
                            Cancel
                          </button>
                        </div>
                      </div>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </section>
      </div>
    </DoctorShell>
  );
}
