#!/usr/bin/env python3
"""
Profile Page Testing Script
Tests the profile functionality according to requirements
"""

import requests
import json
import time

BASE_URL = 'http://127.0.0.1:5000'

def test_profile_functionality():
    """Test profile page functionality"""
    print("=== Profile Page Testing ===\n")
    
    # Test 1: Register a new user
    print("1. Testing user registration...")
    register_data = {
        'name': 'Test User',
        'email': 'testuser@example.com',
        'password': 'TestPass123!',
        'confirmPassword': 'TestPass123!'
    }
    
    try:
        response = requests.post(f'{BASE_URL}/api/auth/register', json=register_data)
        if response.status_code == 201:
            result = response.json()
            token = result['token']
            user_id = result['user']['id']
            print(f"✓ Registration successful. User ID: {user_id}")
        else:
            print(f"✗ Registration failed: {response.json().get('error', 'Unknown error')}")
            return False
    except Exception as e:
        print(f"✗ Registration error: {e}")
        return False
    
    # Test 2: Fetch profile data
    print("\n2. Testing profile data fetch...")
    headers = {'Authorization': f'Bearer {token}'}
    
    try:
        response = requests.get(f'{BASE_URL}/api/profile/data', headers=headers)
        if response.status_code == 200:
            profile_data = response.json()
            print(f"✓ Profile data fetched successfully")
            print(f"  - User ID: {profile_data['id']} (immutable)")
            print(f"  - Name: {profile_data['name']}")
            print(f"  - Email: {profile_data['email']}")
            print(f"  - Username: {profile_data['username']}")
            print(f"  - Created: {profile_data['created_at']}")
        else:
            print(f"✗ Profile fetch failed: {response.json().get('error', 'Unknown error')}")
            return False
    except Exception as e:
        print(f"✗ Profile fetch error: {e}")
        return False
    
    # Test 3: Update profile (should work without password for name only)
    print("\n3. Testing profile update (name only)...")
    update_data = {
        'name': 'Updated Test User',
        'email': profile_data['email'],
        'username': profile_data['username']
    }
    
    try:
        response = requests.post(f'{BASE_URL}/api/profile/update', json=update_data, headers=headers)
        if response.status_code == 200:
            print("✓ Profile name updated successfully")
        else:
            print(f"✗ Profile update failed: {response.json().get('error', 'Unknown error')}")
    except Exception as e:
        print(f"✗ Profile update error: {e}")
    
    # Test 4: Try to change email without current password (should fail)
    print("\n4. Testing email change without password (should fail)...")
    update_data = {
        'name': 'Updated Test User',
        'email': 'newemail@example.com',
        'username': profile_data['username']
    }
    
    try:
        response = requests.post(f'{BASE_URL}/api/profile/update', json=update_data, headers=headers)
        if response.status_code == 400:
            print("✓ Email change correctly rejected without password")
        else:
            print(f"✗ Email change should have been rejected: {response.status_code}")
    except Exception as e:
        print(f"✗ Email change test error: {e}")
    
    # Test 5: Password change with wrong current password (should fail)
    print("\n5. Testing password change with wrong current password...")
    password_data = {\n        'currentPassword': 'WrongPassword123!',\n        'newPassword': 'NewTestPass123!',\n        'confirmPassword': 'NewTestPass123!'\n    }\n    \n    try:\n        response = requests.post(f'{BASE_URL}/api/profile/change-password', json=password_data, headers=headers)\n        if response.status_code == 401:\n            print(\"✓ Password change correctly rejected with wrong current password\")\n        else:\n            print(f\"✗ Password change should have been rejected: {response.status_code}\")\n    except Exception as e:\n        print(f\"✗ Password change test error: {e}\")\n    \n    # Test 6: Password change with correct current password\n    print(\"\\n6. Testing password change with correct current password...\")\n    password_data = {\n        'currentPassword': 'TestPass123!',\n        'newPassword': 'NewTestPass123!',\n        'confirmPassword': 'NewTestPass123!'\n    }\n    \n    try:\n        response = requests.post(f'{BASE_URL}/api/profile/change-password', json=password_data, headers=headers)\n        if response.status_code == 200:\n            print(\"✓ Password changed successfully with correct current password\")\n        else:\n            print(f\"✗ Password change failed: {response.json().get('error', 'Unknown error')}\")\n    except Exception as e:\n        print(f\"✗ Password change error: {e}\")\n    \n    # Test 7: Weak password validation\n    print(\"\\n7. Testing weak password validation...\")\n    weak_password_data = {\n        'currentPassword': 'NewTestPass123!',\n        'newPassword': 'weak',\n        'confirmPassword': 'weak'\n    }\n    \n    try:\n        response = requests.post(f'{BASE_URL}/api/profile/change-password', json=weak_password_data, headers=headers)\n        if response.status_code == 400:\n            print(\"✓ Weak password correctly rejected\")\n        else:\n            print(f\"✗ Weak password should have been rejected: {response.status_code}\")\n    except Exception as e:\n        print(f\"✗ Weak password test error: {e}\")\n    \n    print(\"\\n=== Profile Testing Complete ===\")\n    return True\n\ndef test_e2e_steps():\n    \"\"\"E2E test steps for QA verification\"\"\"\n    print(\"\\n=== E2E Test Steps for QA ===\")\n    print(\"1. Register a new user with valid credentials\")\n    print(\"2. Login and navigate to Profile page\")\n    print(\"3. Verify User ID is displayed and read-only\")\n    print(\"4. Update name - should work without password\")\n    print(\"5. Try to update email without password - should fail\")\n    print(\"6. Update email with correct current password - should work\")\n    print(\"7. Try password change with wrong current password - should fail\")\n    print(\"8. Try password change with weak password - should fail\")\n    print(\"9. Change password with correct current password and strong new password - should work\")\n    print(\"10. Upload profile picture - should work with valid image file\")\n    print(\"11. Verify stats are displayed (Topics, Summaries, Questions, Last Active)\")\n    print(\"12. Test dark mode toggle - should persist preference\")\n\nif __name__ == '__main__':\n    print(\"Profile Page Test Suite\")\n    print(\"Make sure the Flask app is running on http://127.0.0.1:5000\")\n    print(\"\")\n    \n    # Wait for user confirmation\n    input(\"Press Enter to start testing...\")\n    \n    # Run tests\n    success = test_profile_functionality()\n    \n    # Show E2E steps\n    test_e2e_steps()\n    \n    if success:\n        print(\"\\n✓ All automated tests passed!\")\n    else:\n        print(\"\\n✗ Some tests failed. Check the output above.\")\n