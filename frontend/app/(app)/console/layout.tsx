import ConsoleNav from "@/components/ConsoleNav";

// The admin area. Overview is the monitoring dashboard; the sub-nav reaches the canon controls.
export default function ConsoleLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <div className="applead">
        <p className="kicker">Console</p>
        <h1>Monitoring and canon</h1>
      </div>
      <ConsoleNav />
      {children}
    </>
  );
}
