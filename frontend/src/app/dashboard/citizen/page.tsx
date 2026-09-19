"use client";

import { useCallback, useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Card } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { Select } from "@/components/ui/Select";
import {
    useCitizenAreas, useCitizenHome, usePrevent, useSubscribeWhatsApp,
    type CitizenHome, type TimelineFuture,
} from "@/hooks/useCitizen";
import {
    Navigation, ArrowLeftRight, Wind, Bus, AlertTriangle, MessageCircle,
    Share2, Clock, MapPin, ShieldCheck, CloudRain, Radio, Landmark, Zap, Check,
} from "lucide-react";

type Mode = "citizen" | "city";

export default function CitizenPage() {
    const [origin, setOrigin] = useState("koramangala");
    const [destination, setDestination] = useState("whitefield");
    const [mode, setMode] = useState<Mode>("citizen");
    const [toast, setToast] = useState<string | null>(null);

    const { data: areasData } = useCitizenAreas();
    const { data, isLoading } = useCitizenHome(origin, destination);
    const prevent = usePrevent();
    const subscribe = useSubscribeWhatsApp();

    const areaOptions = useMemo(
        () => (areasData?.areas ?? []).map((a) => ({ value: a.id, label: a.name })),
        [areasData]
    );

    const showToast = useCallback((msg: string) => {
        setToast(msg);
        setTimeout(() => setToast(null), 4200);
    }, []);

    const swap = useCallback(() => {
        setOrigin(destination);
        setDestination(origin);
    }, [origin, destination]);

    const startNavigation = useCallback(() => {
        if (!data) return;
        const { origin: o, destination: d } = data.route.coords;
        window.open(
            `https://www.google.com/maps/dir/?api=1&origin=${o.lat},${o.lon}&destination=${d.lat},${d.lon}&travelmode=driving`,
            "_blank"
        );
    }, [data]);

    const shareRoute = useCallback(async () => {
        if (!data) return;
        const r = data.route;
        const via = (r.use_suggested ? r.suggested.via : r.usual.via).join(" → ");
        const mins = r.use_suggested ? r.suggested.minutes : r.usual.minutes;
        const text = `🚗 Leaving ${r.origin} for ${r.destination} — ~${mins} min via ${via}.` +
            (r.delay_cause ? ` Heads up: ${r.delay_cause}.` : "") + " (via NeuroCity)";
        try {
            await navigator.clipboard.writeText(text);
            showToast("Route copied — paste it to family on WhatsApp");
        } catch {
            showToast("Couldn't access clipboard");
        }
    }, [data, showToast]);

    const onPrevent = useCallback(async (f: TimelineFuture) => {
        try {
            const receipt = await prevent.mutateAsync(f.corridor);
            showToast(
                `✅ ${receipt.corridor_name}: green ${receipt.green_before_s}s → ${receipt.green_after_s}s, ` +
                `advisory to ${receipt.advisory_recipients.toLocaleString("en-IN")} people. ` +
                `Congestion dropping ~${receipt.expected_congestion_drop_pct}%.`
            );
        } catch {
            showToast("Intervention failed — try again");
        }
    }, [prevent, showToast]);

    const onSubscribe = useCallback(async () => {
        try {
            const res = await subscribe.mutateAsync(origin);
            showToast(`✅ Subscribed for ${res.area}. Sample: "${res.sample_message.slice(0, 80)}…"`);
        } catch {
            showToast("Subscription failed — try again");
        }
    }, [subscribe, origin, showToast]);

    return (
        <div className="space-y-5">
            {/* Header: where you are, where you're going, mode toggle */}
            <div className="flex items-end justify-between flex-wrap gap-3">
                <div>
                    <h2 className="text-xl font-display font-bold text-nc-text-primary flex items-center gap-2">
                        <MapPin className="w-5 h-5 text-nc-blue" />
                        Your Bengaluru, right now
                    </h2>
                    {data && (
                        <p className="text-sm text-nc-text-dim mt-0.5 flex items-center gap-2 flex-wrap">
                            <span className="inline-flex items-center gap-1 text-nc-success"><Radio className="w-3 h-3" /> live</span>
                            <span>·</span>
                            <span className="inline-flex items-center gap-1">
                                {data.context.weather.is_rain && <CloudRain className="w-3 h-3" />}
                                {data.context.weather.condition}
                            </span>
                            <span>·</span>
                            <span>{data.context.is_peak ? "peak hour" : "off-peak"}</span>
                            {data.context.events.map((e) => (
                                <Badge key={e.name} variant="warning" size="sm">{e.name}</Badge>
                            ))}
                        </p>
                    )}
                </div>
                <div className="flex items-center gap-2 flex-wrap">
                    <div className="w-40"><Select options={areaOptions} value={origin} onChange={(e) => setOrigin(e.target.value)} /></div>
                    <button onClick={swap} title="Swap" className="p-2 rounded-nc border border-nc-border text-nc-text-dim hover:text-nc-text-primary transition-colors">
                        <ArrowLeftRight className="w-3.5 h-3.5" />
                    </button>
                    <div className="w-40"><Select options={areaOptions} value={destination} onChange={(e) => setDestination(e.target.value)} /></div>
                    <div className="flex rounded-nc border border-nc-border overflow-hidden ml-1">
                        <button onClick={() => setMode("citizen")} className={`px-3 py-1.5 text-xs font-medium transition-colors ${mode === "citizen" ? "bg-nc-blue/20 text-nc-blue" : "text-nc-text-dim hover:text-nc-text-primary"}`}>
                            Citizen
                        </button>
                        <button onClick={() => setMode("city")} className={`flex items-center gap-1 px-3 py-1.5 text-xs font-medium transition-colors ${mode === "city" ? "bg-nc-prediction/20 text-nc-prediction" : "text-nc-text-dim hover:text-nc-text-primary"}`}>
                            <Landmark className="w-3 h-3" /> City Mode
                        </button>
                    </div>
                </div>
            </div>

            {isLoading || !data ? (
                <div className="space-y-4">
                    {[...Array(3)].map((_, i) => <div key={i} className="nc-skeleton h-36 rounded-nc" />)}
                </div>
            ) : mode === "citizen" ? (
                <CitizenMode
                    data={data}
                    onNavigate={startNavigation}
                    onShare={shareRoute}
                    onSubscribe={onSubscribe}
                    subscribing={subscribe.isPending}
                    showToast={showToast}
                />
            ) : (
                <CityMode data={data} onPrevent={onPrevent} preventing={prevent.isPending} />
            )}

            {/* Toast */}
            <AnimatePresence>
                {toast && (
                    <motion.div
                        initial={{ opacity: 0, y: 20, x: "-50%" }}
                        animate={{ opacity: 1, y: 0, x: "-50%" }}
                        exit={{ opacity: 0, y: 20, x: "-50%" }}
                        className="fixed bottom-6 left-1/2 z-[1000] max-w-lg px-4 py-2.5 rounded-nc bg-nc-bg-secondary border border-nc-blue/30 text-nc-text-primary text-xs shadow-lg"
                    >
                        {toast}
                    </motion.div>
                )}
            </AnimatePresence>
        </div>
    );
}

// ─────────────────────────────────────────────────────────────
// CITIZEN MODE — do-this-now cards
// ─────────────────────────────────────────────────────────────
function CitizenMode({
    data, onNavigate, onShare, onSubscribe, subscribing, showToast,
}: {
    data: CitizenHome;
    onNavigate: () => void;
    onShare: () => void;
    onSubscribe: () => void;
    subscribing: boolean;
    showToast: (m: string) => void;
}) {
    const r = data.route;
    const best = r.use_suggested ? r.suggested : r.usual;
    const aq = data.air_quality;
    const bus = data.bmtc;

    return (
        <>
            {/* GET HOME FASTER */}
            <Card>
                <div className="flex items-center justify-between mb-3">
                    <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest flex items-center gap-2">
                        <Navigation className="w-3.5 h-3.5 text-nc-blue" /> Get there faster
                    </h3>
                    {r.delay_vs_normal_min > 0 && (
                        <Badge variant="warning" size="sm">+{r.delay_vs_normal_min} min vs normal</Badge>
                    )}
                </div>

                <div className="flex items-baseline gap-3 flex-wrap mb-1">
                    <span className="text-3xl font-display font-bold text-gradient-blue">{best.minutes} min</span>
                    <span className="text-sm text-nc-text-dim">{r.origin} → {r.destination} · {r.distance_km} km</span>
                </div>
                <p className="text-xs text-nc-text-secondary mb-1.5">via {best.via.join(" → ")}</p>

                {r.delay_cause && (
                    <p className="text-xs text-nc-warning mb-2 flex items-center gap-1.5">
                        <AlertTriangle className="w-3.5 h-3.5" /> {r.delay_cause}
                    </p>
                )}
                {r.use_suggested ? (
                    <p className="text-xs text-nc-success mb-3 flex items-center gap-1.5">
                        <ShieldCheck className="w-3.5 h-3.5" />
                        Suggested route saves you {r.time_saved_min} min over your usual ({r.usual.minutes} min via {r.usual.via.join(" → ")})
                    </p>
                ) : (
                    <p className="text-xs text-nc-text-dim mb-3">Your usual route is still the fastest option right now.</p>
                )}

                <div className="flex gap-2 flex-wrap">
                    <button onClick={onNavigate} className="flex items-center gap-1.5 px-3.5 py-2 rounded-nc bg-nc-blue text-black text-xs font-semibold hover:opacity-90 transition-opacity">
                        <Navigation className="w-3.5 h-3.5" /> Start Navigation
                    </button>
                    <button onClick={onShare} className="flex items-center gap-1.5 px-3.5 py-2 rounded-nc border border-nc-border text-nc-text-primary text-xs font-medium hover:bg-white/5 transition-colors">
                        <Share2 className="w-3.5 h-3.5" /> Share with Family
                    </button>
                </div>
            </Card>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                {/* AIR QUALITY */}
                <Card>
                    <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-3 flex items-center gap-2">
                        <Wind className="w-3.5 h-3.5 text-nc-pollution" /> Air quality near you
                    </h3>
                    {aq ? (
                        <>
                            <div className="flex items-baseline gap-2 mb-1.5">
                                <span className="text-2xl font-bold" style={{ color: aq.color }}>{aq.pm25}</span>
                                <span className="text-xs text-nc-text-dim">µg/m³ PM2.5 · {aq.station}</span>
                                <Badge variant={aq.pm25 <= 35 ? "success" : aq.pm25 <= 55 ? "warning" : "critical"} size="sm">{aq.level}</Badge>
                            </div>
                            <p className="text-xs text-nc-text-primary mb-2">{aq.tip}</p>
                            {aq.mask_recommended && (
                                <p className="text-[11px] text-nc-warning mb-2">😷 Mask recommended if you&rsquo;re outdoors for long.</p>
                            )}
                            {aq.best_window ? (
                                <div className="nc-glass rounded-nc p-2.5 flex items-center justify-between gap-2">
                                    <p className="text-[11px] text-nc-text-secondary">{aq.best_window.text}</p>
                                    <button
                                        onClick={() => showToast(`⏰ Reminder set for ${aq.best_window!.label} — we'll ping you when the air clears.`)}
                                        className="flex-shrink-0 text-[11px] px-2.5 py-1 rounded bg-nc-pollution/20 text-nc-pollution font-medium"
                                    >
                                        Set Reminder
                                    </button>
                                </div>
                            ) : (
                                <p className="text-[11px] text-nc-text-dim">No better window needed — now is as good as it gets today.</p>
                            )}
                        </>
                    ) : (
                        <p className="text-xs text-nc-text-dim">Air data unavailable.</p>
                    )}
                </Card>

                {/* BMTC */}
                <Card>
                    <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-3 flex items-center gap-2">
                        <Bus className="w-3.5 h-3.5 text-nc-warning" /> Your BMTC bus
                    </h3>
                    {bus ? (
                        <>
                            <div className="flex items-center gap-2 mb-1.5 flex-wrap">
                                <span className="text-lg font-bold text-nc-text-primary">Route {bus.route}</span>
                                <span className="text-xs text-nc-text-dim">· {bus.corridor}</span>
                                {bus.bunching && <Badge variant="critical" size="sm">bunching</Badge>}
                            </div>
                            <p className="text-xs text-nc-text-secondary mb-1">
                                Usually arrives <span className="text-nc-text-primary font-medium">{bus.scheduled}</span> — today expect{" "}
                                <span className={bus.delay_min > 8 ? "text-nc-warning font-semibold" : "text-nc-success font-semibold"}>
                                    {bus.expected}
                                </span>
                                {bus.delay_min > 2 && <span className="text-nc-text-dim"> (+{Math.round(bus.delay_min)} min{bus.reason ? ` — ${bus.reason}` : ""})</span>}
                            </p>
                            {bus.alternative ? (
                                <div className="nc-glass rounded-nc p-2.5 mt-2 flex items-center justify-between gap-2">
                                    <p className="text-[11px] text-nc-text-secondary">
                                        <span className="text-nc-success font-medium">Faster:</span> Bus {bus.alternative.route} via {bus.alternative.corridor} — only +{Math.round(bus.alternative.delay_min)} min. {bus.alternative.note}.
                                    </p>
                                    <button
                                        onClick={() => showToast(`🔔 Tracking Bus ${bus.alternative!.route} — we'll alert you when it's 2 stops away.`)}
                                        className="flex-shrink-0 text-[11px] px-2.5 py-1 rounded bg-nc-warning/20 text-nc-warning font-medium"
                                    >
                                        Track it
                                    </button>
                                </div>
                            ) : (
                                <p className="text-[11px] text-nc-text-dim mt-2">No faster alternative on this stretch right now.</p>
                            )}
                        </>
                    ) : (
                        <p className="text-xs text-nc-text-dim">No BMTC routes tracked on this corridor.</p>
                    )}
                </Card>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                {/* NEARBY INCIDENTS */}
                <Card>
                    <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-3 flex items-center gap-2">
                        <AlertTriangle className="w-3.5 h-3.5 text-nc-critical" /> Affecting you right now
                    </h3>
                    {data.nearby_incidents.length === 0 ? (
                        <div className="text-center py-6">
                            <Check className="w-6 h-6 text-nc-success mx-auto mb-2" />
                            <p className="text-xs text-nc-text-secondary">Nothing within 4 km of you. Clear roads nearby.</p>
                        </div>
                    ) : (
                        <div className="space-y-2.5">
                            {data.nearby_incidents.map((i) => (
                                <div key={i.id} className="nc-glass rounded-nc p-2.5">
                                    <div className="flex items-center gap-2 mb-0.5">
                                        <span className="text-xs font-semibold text-nc-text-primary">{i.title}</span>
                                        <span className="text-[10px] text-nc-text-dim">{i.distance_km} km away</span>
                                    </div>
                                    {i.description && <p className="text-[11px] text-nc-text-dim mb-1">{i.description}</p>}
                                    <p className="text-[11px] text-nc-blue">→ {i.what_to_do}</p>
                                </div>
                            ))}
                        </div>
                    )}
                </Card>

                {/* WHATSAPP */}
                <Card>
                    <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-3 flex items-center gap-2">
                        <MessageCircle className="w-3.5 h-3.5 text-nc-success" /> WhatsApp alerts
                    </h3>
                    <p className="text-xs text-nc-text-secondary mb-3">
                        Get warned <span className="text-nc-text-primary font-medium">before</span> jams form on your routes —
                        {" "}{data.whatsapp.subscribed_in_area.toLocaleString("en-IN")} people near {data.you_are_near} already subscribed.
                    </p>
                    <button
                        onClick={onSubscribe}
                        disabled={subscribing}
                        className="flex items-center gap-1.5 px-3.5 py-2 rounded-nc bg-nc-success/90 text-black text-xs font-semibold hover:opacity-90 transition-opacity disabled:opacity-50 mb-3"
                    >
                        <MessageCircle className="w-3.5 h-3.5" /> {subscribing ? "Subscribing…" : "Get alerts on WhatsApp"}
                    </button>
                    {data.whatsapp.recent.length > 0 && (
                        <div className="space-y-1.5">
                            <p className="text-[10px] uppercase tracking-wider text-nc-text-dim">Recently sent nearby</p>
                            {data.whatsapp.recent.map((w, i) => (
                                <p key={i} className="text-[11px] text-nc-text-secondary nc-glass rounded-nc p-2">{w.message}</p>
                            ))}
                        </div>
                    )}
                </Card>
            </div>
        </>
    );
}

// ─────────────────────────────────────────────────────────────
// CITY MODE — Time Machine (past → now → future) + Prevent
// ─────────────────────────────────────────────────────────────
function CityMode({
    data, onPrevent, preventing,
}: {
    data: CitizenHome;
    onPrevent: (f: TimelineFuture) => void;
    preventing: boolean;
}) {
    const t = data.timeline;
    return (
        <>
            <Card>
                <p className="text-xs text-nc-text-secondary flex items-center gap-2">
                    <Zap className="w-3.5 h-3.5 text-nc-warning" /> {t.per_commuter_cost.text}
                </p>
            </Card>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
                {/* PAST */}
                <Card>
                    <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-3 flex items-center gap-2">
                        <Clock className="w-3.5 h-3.5" /> Past — how today unfolded
                    </h3>
                    {t.past.length === 0 ? (
                        <p className="text-xs text-nc-text-dim">Too early — today&rsquo;s history builds up after 10 AM.</p>
                    ) : (
                        <div className="space-y-2.5">
                            {t.past.map((p, i) => (
                                <div key={i} className="flex items-start gap-2.5">
                                    <span className="text-[10px] font-mono text-nc-text-dim mt-0.5 w-10">{p.time}</span>
                                    <div>
                                        <p className="text-xs text-nc-text-primary">{p.title}</p>
                                        <p className="text-[11px] text-nc-success">✓ {p.outcome}</p>
                                    </div>
                                </div>
                            ))}
                        </div>
                    )}
                </Card>

                {/* NOW */}
                <Card>
                    <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-3 flex items-center gap-2">
                        <Radio className="w-3.5 h-3.5 text-nc-success" /> Now — live
                    </h3>
                    {t.now.length === 0 ? (
                        <p className="text-xs text-nc-text-dim">City is flowing freely.</p>
                    ) : (
                        <div className="space-y-2.5">
                            {t.now.map((n) => (
                                <div key={n.corridor} className="nc-glass rounded-nc p-2.5">
                                    <div className="flex items-center gap-2 mb-1">
                                        <span className="text-xs font-semibold text-nc-text-primary">{n.name}</span>
                                        <Badge variant={n.congestion_pct >= 80 ? "critical" : "warning"} size="sm">{n.level}</Badge>
                                        {n.intervention_active && <Badge variant="success" size="sm">✓ intervention active</Badge>}
                                    </div>
                                    <p className="text-[11px] text-nc-text-dim">{n.congestion_pct}% congested · {n.speed_kmph} km/h</p>
                                </div>
                            ))}
                        </div>
                    )}
                </Card>

                {/* FUTURE */}
                <Card>
                    <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-3 flex items-center gap-2">
                        <Zap className="w-3.5 h-3.5 text-nc-prediction" /> Future — predicted
                    </h3>
                    {t.future.length === 0 ? (
                        <p className="text-xs text-nc-text-dim">No jams predicted in the next hour.</p>
                    ) : (
                        <div className="space-y-2.5">
                            {t.future.map((f) => (
                                <div key={f.corridor} className="nc-glass rounded-nc p-2.5">
                                    <div className="flex items-center gap-2 mb-1 flex-wrap">
                                        <span className="text-xs font-semibold text-nc-text-primary">{f.name}</span>
                                        <Badge variant={f.state === "jam_now" ? "critical" : "warning"} size="sm">
                                            {f.state === "jam_now" ? "jammed now" : `jam in ~${f.eta_minutes} min`}
                                        </Badge>
                                        <span className="text-[10px] text-nc-text-dim">{f.confidence}% confident</span>
                                    </div>
                                    <button
                                        onClick={() => onPrevent(f)}
                                        disabled={preventing}
                                        className="mt-1 text-[11px] px-2.5 py-1 rounded bg-nc-prediction/20 text-nc-prediction font-semibold hover:bg-nc-prediction/30 transition-colors disabled:opacity-50"
                                    >
                                        {f.state === "jam_now" ? "⚡ Relieve now" : "🛡 Prevent this jam"}
                                    </button>
                                </div>
                            ))}
                        </div>
                    )}
                </Card>
            </div>
        </>
    );
}
