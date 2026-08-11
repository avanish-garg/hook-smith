import time
import sys
import httpx

# Configuration
BASE_URL = "http://localhost:8000/api/v1"
API_KEY = "northline_super_secret_api_key_123"

headers = {
    "X-API-Key": API_KEY,
    "Content-Type": "application/json"
}

def run_tests():
    print("=" * 60)
    print("[INFO] Starting Lead Automation System Integration Tests")
    print("=" * 60)

    # 1. Test Health Check Endpoint
    print("\n[Test 1] Verifying server health check...")
    try:
        response = httpx.get(f"{BASE_URL}/health", timeout=5.0)
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.json()}")
        if response.status_code != 200:
            print("[FAIL] Health check failed. Exiting.")
            sys.exit(1)
    except Exception as e:
        print(f"[FAIL] Failed to connect to server: {e}")
        print("Please ensure FastAPI is running on http://localhost:8000")
        sys.exit(1)

    # 2. Test Enrichment Endpoint
    print("\n[Test 2] Testing lead data enrichment...")
    enrichment_payload = {
        "name": "Alice Smith",
        "email": "alice@stripe.com",
        "company": "Stripe"
    }
    response = httpx.post(f"{BASE_URL}/enrich", json=enrichment_payload, headers=headers)
    print(f"Status Code: {response.status_code}")
    enrichment_result = response.json()
    print(f"Response: {enrichment_result}")
    
    assert response.status_code == 200, "Enrichment failed!"
    assert enrichment_result.get("company_size") == "1000-5000", "Stripe size mismatch!"
    assert "stripe" in enrichment_result.get("linkedin_url"), "LinkedIn URL mismatch!"
    print("[PASS] Enrichment test passed!")

    # 3. Test Intent Classification Endpoint (Sales Enquiry)
    print("\n[Test 3] Testing AI intent classification (Sales Enquiry)...")
    classification_payload = {
        "message": "I'm interested in buying your AI workflow automation software. Can you send a quote?"
    }
    response = httpx.post(f"{BASE_URL}/classify", json=classification_payload, headers=headers)
    print(f"Status Code: {response.status_code}")
    classification_result = response.json()
    print(f"Response: {classification_result}")
    
    assert response.status_code == 200, "Classification failed!"
    assert classification_result.get("intent") == "sales_enquiry", "Should be classified as sales_enquiry"
    print("[PASS] Sales intent classification test passed!")

    # 4. Test Intent Classification Endpoint (Spam)
    print("\n[Test 4] Testing AI intent classification (Spam Heuristic)...")
    classification_payload_spam = {
        "message": "Double your crypto investments in 24 hours! Visit our casino now!"
    }
    response = httpx.post(f"{BASE_URL}/classify", json=classification_payload_spam, headers=headers)
    print(f"Status Code: {response.status_code}")
    classification_result_spam = response.json()
    print(f"Response: {classification_result_spam}")
    
    assert response.status_code == 200, "Classification failed!"
    assert classification_result_spam.get("intent") == "spam", "Should be classified as spam"
    print("[PASS] Spam intent classification test passed!")

    # 5. Test Storing Lead
    print("\n[Test 5] Testing lead persistence endpoint (/leads)...")
    lead_payload = {
        "name": "Alice Smith",
        "email": "alice@stripe.com",
        "company": "Stripe",
        "message": "Interested in sales automation",
        "linkedin_url": enrichment_result.get("linkedin_url"),
        "company_size": enrichment_result.get("company_size"),
        "industry": enrichment_result.get("industry"),
        "intent": classification_result.get("intent"),
        "confidence": classification_result.get("confidence")
    }
    response = httpx.post(f"{BASE_URL}/leads", json=lead_payload, headers=headers)
    print(f"Status Code: {response.status_code}")
    lead_result = response.json()
    print(f"Response: {lead_result}")
    
    assert response.status_code == 201, "Lead creation failed!"
    assert lead_result.get("status") == "success", "Response status should be success"
    print("[PASS] Lead persistence test passed!")

    # 6. Test Retrieving Leads
    print("\n[Test 6] Testing leads retrieval endpoint (/leads)...")
    response = httpx.get(f"{BASE_URL}/leads", headers=headers)
    print(f"Status Code: {response.status_code}")
    leads_list = response.json()
    print(f"Total leads retrieved: {len(leads_list)}")
    print(f"Latest Lead: {leads_list[0] if leads_list else 'None'}")
    
    assert response.status_code == 200, "Retrieving leads failed!"
    assert len(leads_list) > 0, "Retrieve list should contain at least 1 item"
    assert leads_list[0].get("email") == "alice@stripe.com", "Retrieved lead email mismatch!"
    print("[PASS] Lead retrieval test passed!")

    print("\n" + "=" * 60)
    print("[SUCCESS] ALL API INTEGRATION TESTS PASSED SUCCESSFULLY!")
    print("=" * 60)


if __name__ == "__main__":
    time.sleep(1)
    run_tests()
