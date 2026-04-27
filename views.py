from django.shortcuts import render
from django.http import HttpResponseRedirect
from django.contrib.auth.decorators import login_required
from django.urls import reverse
from .models import Course, Enrollment, Question, Choice, Submission
import logging

logger = logging.getLogger(__name__)


def get_enrollment(user, course_id):
    try:
        course = Course.objects.get(pk=course_id)
        enrollment = Enrollment.objects.get(user=user, course=course)
        return enrollment
    except (Course.DoesNotExist, Enrollment.DoesNotExist):
        return None


def popular_course_list(request):
    context = {}
    if request.user.is_authenticated:
        courses = Course.objects.filter(total_enrollment__gt=0)
        for course in courses:
            if Enrollment.objects.filter(user=request.user, course=course).exists():
                course.is_enrolled = True
        context['course_list'] = courses
    else:
        context['course_list'] = Course.objects.filter(total_enrollment__gt=0)
    return render(request, 'onlinecourse/course_list_bootstrap.html', context)


def enroll(request, course_id):
    course = Course.objects.get(pk=course_id)
    user = request.user
    is_enrolled = Enrollment.objects.filter(user=user, course=course).exists()
    if not is_enrolled and user.is_authenticated:
        enrollment = Enrollment.objects.create(user=user, course=course, mode='honor')
        course.total_enrollment += 1
        course.save()
    return HttpResponseRedirect(reverse(viewname='onlinecourse:course_details', args=(course.id,)))


@login_required
def course_details(request, course_id):
    context = {}
    try:
        course = Course.objects.get(pk=course_id)
        context['course'] = course
        if Enrollment.objects.filter(user=request.user, course=course).exists():
            context['is_enrolled'] = True
    except Course.DoesNotExist:
        logger.error("Course not found: %s", course_id)
    return render(request, 'onlinecourse/course_details_bootstrap.html', context)


@login_required
def submit(request, course_id):
    user = request.user
    course = Course.objects.get(pk=course_id)

    try:
        enrollment = Enrollment.objects.get(user=user, course=course)
    except Enrollment.DoesNotExist:
        return HttpResponseRedirect(reverse('onlinecourse:course_details', args=(course_id,)))

    submission = Submission.objects.create(enrollment=enrollment)

    submitted_answers = []
    for key, values in request.POST.items():
        if key.startswith('choice'):
            for value in request.POST.getlist(key):
                submitted_answers.append(value)

    choices = Choice.objects.filter(id__in=submitted_answers)
    for choice in choices:
        submission.choices.add(choice)
    submission.save()

    return HttpResponseRedirect(
        reverse('onlinecourse:show_exam_result', args=(course_id, submission.id))
    )


@login_required
def show_exam_result(request, course_id, submission_id):
    context = {}
    course = Course.objects.get(pk=course_id)
    submission = Submission.objects.get(pk=submission_id)
    choices = submission.choices.all()

    total_score = 0
    question_results = []

    for question in course.question_set.all():
        selected_ids = choices.filter(question=question).values_list('id', flat=True)
        is_correct = question.is_get_score(selected_ids)
        if is_correct:
            total_score += question.grade

        question_results.append({
            'question': question,
            'selected_choices': choices.filter(question=question),
            'is_correct': is_correct,
        })

    context['course'] = course
    context['total_score'] = total_score
    context['question_results'] = question_results
    context['submission'] = submission

    return render(request, 'onlinecourse/exam_result_bootstrap.html', context)
