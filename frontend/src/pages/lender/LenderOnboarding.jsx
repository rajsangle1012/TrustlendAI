
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import "../../styles/onboarding.css";

export default function LenderOnboarding() {
  const navigate = useNavigate();
  const [submitted, setSubmitted] = useState(false);

  const [form, setForm] = useState({
    bankName: "",
    employeeId: "",
    fullName: "",
    email: "",
    phone: "",
    designation: "",
    department: "",
    branchName: "",
    branchAddress: ""
  });

  const update = (e) => {
    setForm({ ...form, [e.target.name]: e.target.value });
  };

  const handleSubmit = (e) => {
    e.preventDefault();

    const profile = {
      ...form,
      completedAt: new Date().toISOString()
    };

    localStorage.setItem("trustlend_lender_profile", JSON.stringify(profile));
    setSubmitted(true);
  };

  if (submitted) {
    return (
      <div className="onboarding-page">
        <div className="success-card">
          <div className="success-icon">✓</div>
          <h1>Lender profile submitted!</h1>
          <p>Your lender onboarding information has been saved in this prototype.</p>
          <button onClick={() => navigate("/select-role")}>
            Back to role selection
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="onboarding-page">
      <div className="onboarding-container">
        <div className="onboarding-heading">
          <span className="eyebrow">TRUSTLENDAI / LENDER</span>
          <h1>Set up your lender profile.</h1>
          <p>Register your institutional and professional details.</p>
        </div>

        <form onSubmit={handleSubmit}>
          <section className="form-section">
            <h2>01. Institution details</h2>
            <p>Tell us about your financial institution.</p>

            <div className="form-grid">
              <label>
                Bank / financial institution *
                <select name="bankName" value={form.bankName} onChange={update} required>
                  <option value="">Select institution</option>
                  <option>TrustLend Demo Bank</option>
                  <option>National MSME Finance</option>
                  <option>Unity Business Bank</option>
                  <option>Other</option>
                </select>
              </label>
              <label>
                Employee ID *
                <input name="employeeId" value={form.employeeId} onChange={update} required placeholder="Employee identification number" />
              </label>
              <label>
                Department *
                <select name="department" value={form.department} onChange={update} required>
                  <option value="">Select department</option>
                  <option>Credit</option>
                  <option>MSME Lending</option>
                  <option>Risk Management</option>
                  <option>Loan Operations</option>
                  <option>Branch Banking</option>
                  <option>Other</option>
                </select>
              </label>
            </div>
          </section>

          <section className="form-section">
            <h2>02. Professional information</h2>
            <p>Enter your official contact details.</p>

            <div className="form-grid">
              <label>
                Full name *
                <input name="fullName" value={form.fullName} onChange={update} required placeholder="Your full name" />
              </label>
              <label>
                Official email *
                <input type="email" name="email" value={form.email} onChange={update} required placeholder="name@institution.com" />
              </label>
              <label>
                Mobile number *
                <input type="tel" name="phone" value={form.phone} onChange={update} required pattern="[0-9]{10}" maxLength="10" placeholder="10-digit mobile number" />
              </label>
              <label>
                Designation *
                <input name="designation" value={form.designation} onChange={update} required placeholder="e.g. Credit Manager" />
              </label>
            </div>
          </section>

          <section className="form-section">
            <h2>03. Branch information</h2>
            <p>Provide your work location.</p>

            <div className="form-grid">
              <label>
                Branch name *
                <input name="branchName" value={form.branchName} onChange={update} required placeholder="Branch name" />
              </label>
              <label className="full-width">
                Branch address *
                <textarea name="branchAddress" value={form.branchAddress} onChange={update} required rows="3" placeholder="Complete branch address" />
              </label>
            </div>
          </section>

          <div className="form-actions">
            <button type="button" className="secondary-button" onClick={() => navigate("/select-role")}>
              Back
            </button>
            <button type="submit" className="primary-button">
              Submit lender profile →
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
