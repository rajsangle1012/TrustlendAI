export default function RoleSelection({ run }) {
  return (
    <main className="role-page">
      <section>
        <small>BORROWER SETUP</small>
        <h1>Build your business profile</h1>
        <p>Use sample documents only. Staff sign in with assigned accounts.</p>
        <button
          className="primary"
          onClick={() => run("role/borrower", {}, "/borrower-onboarding")}
        >
          I'm a Borrower · Continue
        </button>
      </section>
    </main>
  );
}
