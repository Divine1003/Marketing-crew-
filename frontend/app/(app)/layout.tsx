import Nav from "@/components/Nav";

// Wraps the navigable app screens with the persistent top nav. (Root layout owns html/body.)
export default function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <Nav />
      <main>{children}</main>
    </>
  );
}
