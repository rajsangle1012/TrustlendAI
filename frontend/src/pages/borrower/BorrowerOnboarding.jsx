
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import "../../styles/onboarding.css";

export default function BorrowerOnboarding() {
  const navigate = useNavigate();
  const [submitted, setSubmitted] = useState(false);
  const [documents, setDocuments] = useState({});

  const [form, setForm] = useState({
    fullName: "",
    email: "",
    phone: "",
    businessName: "",
    businessType: "",
    udyamNumber: "",
    gstin: "",
    businessAddress: "",
    yearsInBusiness: "",
    annualTurnover: "",
    loanAmount: "",
    loanPurpose: ""
  });

  const update = (e) => {
    setForm({ ...form, [e.target.name]: e.target.value });
  };

  const updateFile = (e) => {
    setDocuments({ ...documents, [e.target.name]: e.target.files[0]?.name || "" });
  };

  const handleSubmit = (e) => {
    e.preventDefault();

    const profile = {
      ...form,
      documents,
      completedAt: new Date().toISOString()
    };

    localStorage.setItem("trustlend_borrower_profile", JSON.stringify(profile));
    setSubmitted(true);
  };

  if (submitted) {
    return (
      <div className="onboarding-page">
        <div className="success-card">
          <div className="success-icon">✓</div>
          <h1>Profile submitted!</h1>
          <p>Your borrower onboarding information has been saved in this prototype.</p>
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
          <span className="eyebrow">TRUSTLENDAI / BORROWER</span>
          <h1>Let's build your business profile.</h1>
          <p>Complete your details to start your MSME loan journey.</p>
        </div>

        <form onSubmit={handleSubmit}>
          <section className="form-section">
            <h2>01. Personal information</h2>
            <p>Tell us who is applying for the loan.</p>

            <div className="form-grid">
              <label>
                Full name *
                <input name="fullName" value={form.fullName} onChange={update} required placeholder="Your full name" />
              </label>
              <label>
                Email address *
                <input type="email" name="email" value={form.email} onChange={update} required placeholder="you@example.com" />
              </label>
              <label>
                Mobile number *
                <input type="tel" name="phone" value={form.phone} onChange={update} required pattern="[0-9]{10}" maxLength="10" placeholder="10-digit mobile number" />
              </label>
            </div>
          </section>

          <section className="form-section">
            <h2>02. Business information</h2>
            <p>Provide details about your business.</p>

            <div className="form-grid">
              <label>
                Business name *
                <input name="businessName" value={form.businessName} onChange={update} required placeholder="Registered business name" />
              </label>
              <label>
                Business type *
                <select name="businessType" value={form.businessType} onChange={update} required>
                  <option value="">Select business type</option>
                  <option>Proprietorship</option>
                  <option>Partnership</option>
                  <option>Private Limited</option>
                  <option>LLP</option>
                  <option>Other</option>
                </select>
              </label>
              <label>
                Udyam registration number
                <input name="udyamNumber" value={form.udyamNumber} onChange={update} placeholder="Optional" />
              </label>
              <label>
                GSTIN
                <input name="gstin" value={form.gstin} onChange={update} maxLength="15" placeholder="Optional" />
              </label>
              <label className="full-width">
                Business address *
                <textarea name="businessAddress" value={form.businessAddress} onChange={update} required placeholder="Complete business address" rows="3" />
              </label>
              <label>
                Years in operation *
                <select name="yearsInBusiness" value={form.yearsInBusiness} onChange={update} required>
                  <option value="">Select duration</option>
                  <option>Less than 1 year</option>
                  <option>1–3 years</option>
                  <option>3–5 years</option>
                  <option>5–10 years</option>
                  <option>10+ years</option>
                </select>
              </label>
              <label>
                Annual turnover *
                <select name="annualTurnover" value={form.annualTurnover} onChange={update} required>
                  <option value="">Select turnover</option>
                  <option>Below ₹10 lakh</option>
                  <option>₹10–25 lakh</option>
                  <option>₹25–50 lakh</option>
                  <option>₹50 lakh–1 crore</option>
                  <option>₹1–5 crore</option>
                  <option>Above ₹5 crore</option>
                </select>
              </label>
            </div>
          </section>

          <section className="form-section">
            <h2>03. Loan requirements</h2>
            <p>Help us understand your funding requirement.</p>

            <div className="form-grid">
              <label>
                Loan amount required (₹) *
                <input type="number" name="loanAmount" value={form.loanAmount} onChange={update} required min="1" placeholder="e.g. 500000" />
              </label>
              <label>
                Purpose of loan *
                <select name="loanPurpose" value={form.loanPurpose} onChange={update} required>
                  <option value="">Select purpose</option>
                  <option>Working capital</option>
                  <option>Business expansion</option>
                  <option>Equipment purchase</option>
                  <option>Inventory purchase</option>
                  <option>Debt refinancing</option>
                  <option>Other</option>
                </select>
              </label>
            </div>
          </section>

          <section className="form-section">
            <h2>04. KYC documents</h2>
            <p>Select sample documents for the prototype. Actual secure uploads will be implemented through the backend.</p>

            <div className="form-grid">
              <label className="upload-field">
                PAN document
                <input type="file" name="panDocument" accept=".pdf,.jpg,.jpeg,.png" onChange={updateFile} />
                <small>{documents.panDocument || "PDF or image"}</small>
              </label>
              <label className="upload-field">
                Aadhaar document
                <input type="file" name="aadhaarDocument" accept=".pdf,.jpg,.jpeg,.png" onChange={updateFile} />
                <small>{documents.aadhaarDocument || "PDF or image"}</small>
              </label>
              <label className="upload-field">
                Business registration
                <input type="file" name="businessDocument" accept=".pdf,.jpg,.jpeg,.png" onChange={updateFile} />
                <small>{documents.businessDocument || "PDF or image"}</small>
              </label>
            </div>
          </section>

          <div className="form-actions">
            <button type="button" className="secondary-button" onClick={() => navigate("/select-role")}>
              Back
            </button>
            <button type="submit" className="primary-button">
              Submit borrower profile →
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
