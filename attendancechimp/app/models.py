"""
models.py — Data model for AttendanceChimp.

AttendanceChimp is an electronic class attendance tool.  Instructors create
courses and lectures; each lecture is assigned a random QR code.  Students
photograph the QR code and upload the image.  The system decodes the QR code,
matches it to a lecture, and records the attendance.

Entities
--------
- InstructorProfile   : extends Django User → instructor-specific data
- StudentProfile  : extends Django User → student-specific data
- Course          : a course taught by one instructor
- Enrollment      : junction table linking students to courses
- Lecture         : a single class meeting (has a QR-code identifier)
- QRCodeUpload    : a student's uploaded QR-code photograph
"""

from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from zoneinfo import ZoneInfo

import logging
import string
import random
from PIL import Image
from pyzbar.pyzbar import decode

logger = logging.getLogger(__name__) # set up tracking, auditing, and debugging
                                                               # allows using logger.warning(), logger.error(), 
                                                               # logger.info(), etc. Better than print() for debuggin... 


# ---------------------------------------------------------------------------
# User profiles
# ---------------------------------------------------------------------------

class InstructorProfile(models.Model):
    """Instructor profile linked to a Django user."""
    
    user = models.OneToOneField(User,  on_delete=models.CASCADE)

class StudentProfile(models.Model):
    """Student profile linked to a Django user."""

    user = models.OneToOneField(User, on_delete=models.CASCADE)



# ---------------------------------------------------------------------------
# Course
# ---------------------------------------------------------------------------
class Course(models.Model):
    """A course taught by an instructor."""

    name = models.CharField(max_length=100)
    instructor = models.ForeignKey(InstructorProfile, on_delete=models.CASCADE)
    meeting_schedule = models.CharField(max_length=100)

    # Course number
    course = models.CharField(max_length=100, unique=True, null=True)

    # Class start and end times
    start_time = models.TimeField(null=True)
    end_time = models.TimeField(null=True)

    # Days on which the class meets
    mon = models.BooleanField(default=False)
    tue = models.BooleanField(default=False)
    wed = models.BooleanField(default=False)
    thu = models.BooleanField(default=False)
    fri = models.BooleanField(default=False)

    # Check whether the class meets on a given day
    def meets_on_day(self, weekday):

        days = [
            self.mon,
            self.tue,
            self.wed,
            self.thu,
            self.fri,
            False,
            False
        ]

        return days[weekday]


# ---------------------------------------------------------------------------
# Enrollment
# ---------------------------------------------------------------------------

class Enrollment(models.Model):
    """Junction table linking  students to courses."""

    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE)
    course = models.ForeignKey(Course, on_delete=models.CASCADE)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["student", "course"], name="unique_student_course")]


# ---------------------------------------------------------------------------
# Lecture
# ---------------------------------------------------------------------------

class Lecture(models.Model):
    """A single class meeting associated with a course. Has a unique QR code indentifier"""

    course = models.ForeignKey(Course, on_delete=models.CASCADE)
    date = models.DateField()
    qr_identifier = models.CharField(max_length=100, unique=True)




# ---------------------------------------------------------------------------
# QR Code Upload
# ---------------------------------------------------------------------------

class QRCodeUpload(models.Model):
    """Stores a student's uploaded QR-code image."""

    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE)
    lecture = models.ForeignKey(Lecture, on_delete=models.SET_NULL,null=True,blank=True)
    image = models.ImageField(upload_to="qr_uploads/")
    uploaded_at = models.DateTimeField(auto_now_add=True)



# ---------------------------------------------------------------------------
# Helper / API functions
# ---------------------------------------------------------------------------


#–––––––––––––––––––––––––––––––––––––––––––––––––––––––––––––––––––––––––––––––––
#–––––––––––––––––––––––––––––––––––––––––––––––––––––––––––––––––––––––––––––––––

def getUploadsForCourse(course):

    # Find the course in our database
    course_obj = Course.objects.filter(course=course).first()

    # If the course doesn't exist, return an empty list
    if course_obj is None:
        return []

    # If the course has no meeting times, return an empty list
    if course_obj.start_time is None or course_obj.end_time is None:
        return []

    # Get all uploads associated with this course
    uploads = QRCodeUpload.objects.filter(lecture__course=course_obj)

    # Make an empty list to store valid uploads
    valid_uploads = []

    chicago = ZoneInfo("America/Chicago")

    # Check each upload
    for upload in uploads:

        # Convert the upload timestamp to Chicago time
        local_time = timezone.localtime(upload.uploaded_at, chicago)

        # Find the weekday and time of the upload
        weekday = local_time.weekday()
        upload_time = local_time.time()

        # Check whether the course meets on this day
        if course_obj.meets_on_day(weekday):

            # Check whether the upload was during class hours
            if course_obj.start_time <= upload_time <= course_obj.end_time:

                valid_uploads.append(upload)

    return valid_uploads

##------------------------------------------------------------------------------------------
##------------------------------------------------------------------------------------------
def decodeQR(image):

    try:
        # Open the image
        pic = Image.open(image)

        # Identify QR codes in the image
        qr_codes = decode(pic)

        # Check each detected code
        for code in qr_codes:

            if code.type == "QRCODE":

                # Convert the QR data to a string
                return code.data.decode("utf-8")

        # No QR code was found
        return None

    except (OSError):
        return None
