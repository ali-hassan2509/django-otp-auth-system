import random
from django.shortcuts import render, redirect
from django.contrib.auth import login, logout
from django.contrib import messages
from .forms import SignUpForm, OTPVerificationForm
from .models import CustomUser
from django.conf import settings
from twilio.rest import Client
from twilio.base.exceptions import TwilioRestException

def send_otp(phone_number, otp):
    """Sends OTP using Twilio. Returns True on success, False on failure."""
    try:
        client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
        message_body = f"Your login OTP is: {otp}"
        
        message = client.messages.create(
            body=message_body,
            from_=settings.TWILIO_PHONE_NUMBER,
            to=phone_number 
        )
        print(f"OTP sent successfully to {phone_number}. SID: {message.sid}")
        return True
    except TwilioRestException as e:
        print(f"Twilio error sending OTP to {phone_number}: {e}")
        return False
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
        return False

def format_pk_number(number):
    """
    Formats a Pakistani phone number into the correct E.164 format.
    Examples:
    '03123192501' -> '+923123192501'
    '3123192501'  -> '+923123192501'
    '923123192501' -> '+923123192501'
    '+923123192501' -> '+923123192501'
    """
    # Remove any non-digit characters except the leading '+'
    number = "".join(filter(lambda char: char.isdigit() or char == '+', number))
    
    if number.startswith('+92'):
        return number
    if number.startswith('92'):
        return f"+{number}"
    if number.startswith('0'):
        return f"+92{number[1:]}"
    # Assumes number is given without country code, e.g., 3123192501
    return f"+92{number}"

def signup_view(request):
    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            phone_number_from_form = form.cleaned_data['phone_number']
            
            # Use the robust formatting function to get the correct E.164 number
            formatted_phone_number = format_pk_number(phone_number_from_form)

            print(f"Original number from form: '{phone_number_from_form}', Formatted for Twilio: '{formatted_phone_number}'")
            
            otp = random.randint(100000, 999999)
            
            user, created = CustomUser.objects.get_or_create(phone_number=formatted_phone_number, username=formatted_phone_number)
            user.otp = str(otp)
            user.save()
            
            sms_sent = send_otp(formatted_phone_number, otp)
            
            if not sms_sent:
                messages.error(request, "Failed to send OTP. Please check the phone number and Twilio settings.")
                return render(request, 'accounts/login.html', {'form': form})

            request.session['phone_number'] = formatted_phone_number
            
            context = {
                'form': form,
                'otp_form': OTPVerificationForm(),
                'phone_number': formatted_phone_number,
                'show_otp_modal': True
            }
            messages.success(request, f"An OTP has been sent to {formatted_phone_number}.")
            return render(request, 'accounts/login.html', context)
    else:
        form = SignUpForm()

    return render(request, 'accounts/login.html', {'form': form})

# The rest of your views (verify_otp_view, dashboard_view, logout_view)
# are perfectly fine and do not need any changes.
def verify_otp_view(request):
    if request.method == 'POST':
        phone_number = request.session.get('phone_number')
        if not phone_number:
            messages.error(request, "Session expired. Please sign up again.")
            return redirect('signup')

        otp_form = OTPVerificationForm(request.POST)
        if otp_form.is_valid():
            entered_otp = otp_form.cleaned_data['otp']
            try:
                user = CustomUser.objects.get(phone_number=phone_number)
                if user.otp == entered_otp:
                    user.is_active = True; user.otp = ""; user.save()
                    login(request, user)
                    if 'phone_number' in request.session: del request.session['phone_number']
                    messages.success(request, "Login complete! You are now logged in.")
                    return redirect('dashboard')
                else: messages.error(request, "Invalid OTP. Please try again.")
            except CustomUser.DoesNotExist: messages.error(request, "User not found. Please sign up first.")
        else: messages.error(request, "Invalid form submission.")
        return redirect('signup')
    return redirect('signup')

def dashboard_view(request):
    if not request.user.is_authenticated: return redirect('signup')
    return render(request, 'accounts/dashboard.html')

def logout_view(request):
    logout(request); messages.info(request, "You have been logged out.")
    return redirect('signup')