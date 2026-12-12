import itertools
import shutil
import tempfile
import unittest
from datetime import timedelta
from io import BytesIO
from unittest.mock import patch

from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.models import AnonymousUser
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.template import Context, Template
from django.test import TestCase, override_settings
from django.urls import resolve, reverse
from django.utils import timezone
from PIL import Image as PILImage

from . import views
from .authentication import PhoneAuthBackend
from .forms import (CommentForm, CreatePostForm, LoginForm, SearchForm,
                    TicketForm, UserEditForm, UserRegisterForm)
from .models import Comment, Contact, Image, Post, Ticket, User
from .templatetags import social_extras as extras

PASSWORD = 'Str0ng-pass-123'
TEMP_MEDIA = tempfile.mkdtemp()
_counter = itertools.count(1)


def tearDownModule():
    shutil.rmtree(TEMP_MEDIA, ignore_errors=True)


# ---------------------------------------------------------------- helpers

def make_user(username, **extra):
    """کاربر با phone و email یکتا (فرم‌های پروژه روی مقدار خالی حساس‌اند)."""
    n = next(_counter)
    extra.setdefault('phone', f'0912{n:07d}')
    extra.setdefault('email', f'{username}@example.com')
    return User.objects.create_user(username=username, password=PASSWORD, **extra)


def make_post(author, description='توضیح تست', tags=(), **extra):
    post = Post.objects.create(author=author, description=description, **extra)
    if tags:
        post.tags.add(*tags)
    return post


def make_image_file(name='test.png'):
    buf = BytesIO()
    PILImage.new('RGB', (600, 600), 'red').save(buf, 'PNG')
    return SimpleUploadedFile(name, buf.getvalue(), content_type='image/png')


def login_redirect(url):
    return f"{reverse('social:login')}?next={url}"


# ---------------------------------------------------------------- models

class UserModelTests(TestCase):
    def setUp(self):
        self.ali = make_user('ali')
        self.sara = make_user('sara')

    def test_str_is_username(self):
        self.assertEqual(str(self.ali), 'ali')

    def test_password_is_hashed(self):
        self.assertNotEqual(self.ali.password, PASSWORD)
        self.assertTrue(self.ali.check_password(PASSWORD))

    def test_follow_relations(self):
        Contact.objects.create(user_from=self.ali, user_to=self.sara)
        self.assertEqual(self.ali.get_followings(), [self.sara])
        self.assertEqual(self.sara.get_followers(), [self.ali])
        self.assertEqual(self.ali.get_followers(), [])
        self.assertEqual(self.sara.get_followings(), [])

    def test_following_is_not_symmetrical(self):
        Contact.objects.create(user_from=self.ali, user_to=self.sara)
        self.assertTrue(self.ali.following.filter(pk=self.sara.pk).exists())
        self.assertFalse(self.sara.following.filter(pk=self.ali.pk).exists())
        self.assertTrue(self.sara.followers.filter(pk=self.ali.pk).exists())

    def test_followers_are_ordered_newest_first(self):
        third = make_user('third')
        Contact.objects.create(user_from=self.ali, user_to=third)
        Contact.objects.create(user_from=self.sara, user_to=third)
        Contact.objects.filter(user_from=self.ali).update(created=timezone.now() - timedelta(days=1))
        self.assertEqual(third.get_followers(), [self.sara, self.ali])

    def test_verbose_names(self):
        self.assertEqual(User._meta.verbose_name, 'کاربر')
        self.assertEqual(User._meta.verbose_name_plural, 'کاربران')


class PostModelTests(TestCase):
    def setUp(self):
        self.ali = make_user('ali')
        self.post = make_post(self.ali, 'یک پست تستی')

    def test_defaults(self):
        self.assertEqual(self.post.total_likes, 0)
        self.assertEqual(self.post.total_saves, 0)
        self.assertTrue(self.post.active)

    def test_str(self):
        self.assertEqual(str(self.post), 'ali: یک پست تستی')

    def test_str_truncates_long_description(self):
        post = make_post(self.ali, 'x' * 100)
        self.assertEqual(str(post), 'ali: ' + 'x' * 30)

    def test_get_absolute_url(self):
        self.assertEqual(self.post.get_absolute_url(), f'/posts/detail/{self.post.id}/')

    def test_ordering_newest_first(self):
        Post.objects.filter(pk=self.post.pk).update(created=timezone.now() - timedelta(days=1))
        newer = make_post(self.ali, 'جدیدتر')
        self.assertEqual(list(Post.objects.all()), [newer, self.post])

    def test_likes_and_saves(self):
        sara = make_user('sara')
        self.post.likes.add(sara)
        self.post.saved_by.add(sara)
        self.assertIn(self.post, sara.liked_posts.all())
        self.assertIn(self.post, sara.saved_posts.all())

    def test_tags(self):
        self.post.tags.add('django', 'python')
        self.assertEqual(set(self.post.tags.names()), {'django', 'python'})

    def test_author_posts_related_name(self):
        self.assertEqual(list(self.ali.user_posts.all()), [self.post])

    def test_deleting_author_deletes_posts(self):
        self.ali.delete()
        self.assertEqual(Post.objects.count(), 0)


class CommentModelTests(TestCase):
    def setUp(self):
        self.post = make_post(make_user('ali'))

    def test_comment_is_inactive_by_default(self):
        comment = Comment.objects.create(post=self.post, name='نیما', body='سلام')
        self.assertFalse(comment.active)

    def test_str(self):
        comment = Comment.objects.create(post=self.post, name='نیما', body='سلام')
        self.assertEqual(str(comment), f'نیما: {self.post}')

    def test_related_name(self):
        Comment.objects.create(post=self.post, name='نیما', body='سلام')
        self.assertEqual(self.post.comments.count(), 1)


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class ImageModelTests(TestCase):
    def setUp(self):
        self.post = make_post(make_user('ali'))

    def test_str_with_and_without_title(self):
        self.assertEqual(str(Image.objects.create(post=self.post, title='عنوان')), 'عنوان')
        self.assertEqual(str(Image.objects.create(post=self.post)), 'None')

    def test_image_is_stored_and_resized(self):
        image = Image.objects.create(post=self.post, image_file=make_image_file())
        with PILImage.open(image.image_file.path) as saved:
            self.assertEqual(saved.size, (500, 500))

    def test_delete_removes_file_from_disk(self):
        image = Image.objects.create(post=self.post, image_file=make_image_file())
        path = image.image_file.path
        storage = image.image_file.storage
        self.assertTrue(storage.exists(path))
        image.delete()
        self.assertFalse(storage.exists(path))
        self.assertEqual(Image.objects.count(), 0)


class ContactModelTests(TestCase):
    def test_str(self):
        ali, sara = make_user('ali'), make_user('sara')
        contact = Contact.objects.create(user_from=ali, user_to=sara)
        self.assertEqual(str(contact), 'ali follows sara')


class TicketModelTests(TestCase):
    def make_ticket(self, **extra):
        data = dict(name='رضا', email='r@example.com', phone='09120000000',
                    subject='پیشنهاد', message='سلام')
        data.update(extra)
        return Ticket.objects.create(**data)

    def test_defaults(self):
        ticket = self.make_ticket()
        self.assertEqual(ticket.status, Ticket.Status.NEW)
        self.assertIsNone(ticket.user)
        self.assertIsNotNone(ticket.created)

    def test_str(self):
        self.assertEqual(str(self.make_ticket()), 'پیشنهاد - رضا')

    def test_status_labels(self):
        self.assertEqual(Ticket.Status.NEW.label, 'جدید')
        self.assertEqual(Ticket.Status.IN_PROGRESS.label, 'در حال بررسی')
        self.assertEqual(Ticket.Status.CLOSED.label, 'بسته شد')

    def test_ordering_newest_first(self):
        old = self.make_ticket(name='قدیمی')
        Ticket.objects.filter(pk=old.pk).update(created=timezone.now() - timedelta(days=1))
        new = self.make_ticket(name='جدید')
        self.assertEqual(list(Ticket.objects.all()), [new, old])

    def test_user_is_kept_as_null_when_user_deleted(self):
        user = make_user('ali')
        ticket = self.make_ticket(user=user)
        user.delete()
        ticket.refresh_from_db()
        self.assertIsNone(ticket.user)


# ---------------------------------------------------------------- urls

class UrlTests(TestCase):
    CASES = [
        ('login', [], '/login/'),
        ('logout', [], '/logout/'),
        ('register', [], '/register/'),
        ('edit_user', [], '/user/edit/'),
        ('ticket', [], '/ticket/'),
        ('password_change', [], '/password_change/'),
        ('password_change_done', [], '/password_change/done/'),
        ('password_reset', [], '/password_reset/'),
        ('password_reset_done', [], '/password_reset/done/'),
        ('password_reset_confirm', ['abc', 'tok'], '/password_reset/abc/tok/'),
        ('password_reset_complete', [], '/password_reset/complete/'),
        ('post_list', [], '/posts/'),
        ('post_list_by_tag', ['django'], '/posts/post/django/'),
        ('post_detail', [5], '/posts/detail/5/'),
        ('post_search', [], '/search/'),
        ('post_comment', [5], '/posts/5/comment/'),
        ('user_profile', [5], '/profile/5'),
        ('create_post', [], '/profile/create_post/'),
        ('edit_post', [5], '/profile/create_post/5'),
        ('delete_post', [5], '/profile/delete_post/5'),
        ('delete_image', [5], '/profile/delete_image/5'),
        ('like_post', [], '/like_post/'),
        ('save_post', [], '/save-post/'),
        ('user_list', [], '/users/'),
        ('user_detail', ['ali'], '/users/ali/'),
        ('user_contact', ['ali', 'followers'], '/users/ali/followers'),
        ('user_follow', [], '/follow/'),
    ]

    def test_reverse_and_resolve(self):
        for name, args, path in self.CASES:
            with self.subTest(name=name):
                self.assertEqual(reverse(f'social:{name}', args=args), path)
                self.assertEqual(resolve(path).view_name, f'social:{name}')

    def test_profile_is_available_on_two_paths(self):
        self.assertIs(resolve('/').func, views.profile)
        self.assertIs(resolve('/profile/').func, views.profile)

    def test_function_views_are_wired(self):
        pairs = {
            '/posts/': views.post_list,
            '/search/': views.post_search,
            '/like_post/': views.like_post,
            '/follow/': views.user_follow,
            '/logout/': views.log_out,
        }
        for path, view in pairs.items():
            with self.subTest(path=path):
                self.assertIs(resolve(path).func, view)

    def test_unknown_path_is_404(self):
        self.assertEqual(self.client.get('/no-such-page/').status_code, 404)


# ---------------------------------------------------------------- forms

class LoginFormTests(TestCase):
    def test_fields(self):
        form = LoginForm()
        self.assertEqual(list(form.fields), ['username', 'password'])
        self.assertEqual(form.fields['username'].label, 'Username or Phone')

    def test_requires_both_fields(self):
        form = LoginForm(data={})
        self.assertFalse(form.is_valid())
        self.assertIn('username', form.errors)
        self.assertIn('password', form.errors)


class UserRegisterFormTests(TestCase):
    def data(self, **extra):
        data = {'username': 'newuser', 'first_name': 'نو', 'last_name': 'کاربر',
                'phone': '09123456789', 'password': PASSWORD, 'password2': PASSWORD}
        data.update(extra)
        return data

    def test_valid(self):
        self.assertTrue(UserRegisterForm(data=self.data()).is_valid())

    def test_password_mismatch(self):
        form = UserRegisterForm(data=self.data(password2='other-pass-1'))
        self.assertFalse(form.is_valid())
        self.assertIn('پسورد ها مطابقت ندارند!', form.errors['password2'])

    def test_duplicate_phone(self):
        make_user('ali', phone='09123456789')
        form = UserRegisterForm(data=self.data())
        self.assertFalse(form.is_valid())
        self.assertIn('phone already exists!', form.errors['phone'])

    def test_duplicate_username(self):
        make_user('newuser')
        form = UserRegisterForm(data=self.data())
        self.assertFalse(form.is_valid())
        self.assertIn('username', form.errors)

    def test_username_is_required(self):
        form = UserRegisterForm(data=self.data(username=''))
        self.assertFalse(form.is_valid())
        self.assertIn('username', form.errors)

    def test_password_max_length(self):
        long_pass = 'a' * 21
        form = UserRegisterForm(data=self.data(password=long_pass, password2=long_pass))
        self.assertFalse(form.is_valid())
        self.assertIn('password', form.errors)


class UserEditFormTests(TestCase):
    def setUp(self):
        self.ali = make_user('ali')
        self.sara = make_user('sara')

    def data(self, user, **extra):
        data = {'username': user.username, 'first_name': 'نام', 'last_name': 'خانوادگی',
                'email': user.email, 'phone': user.phone}
        data.update(extra)
        return data

    def test_user_can_keep_own_unique_values(self):
        form = UserEditForm(data=self.data(self.ali), instance=self.ali)
        self.assertTrue(form.is_valid(), form.errors)

    def test_duplicate_username(self):
        form = UserEditForm(data=self.data(self.ali, username='sara'), instance=self.ali)
        self.assertFalse(form.is_valid())
        self.assertIn('username already exists!', form.errors['username'])

    def test_duplicate_phone(self):
        form = UserEditForm(data=self.data(self.ali, phone=self.sara.phone), instance=self.ali)
        self.assertFalse(form.is_valid())
        self.assertIn('phone already exists!', form.errors['phone'])

    def test_duplicate_email(self):
        form = UserEditForm(data=self.data(self.ali, email=self.sara.email), instance=self.ali)
        self.assertFalse(form.is_valid())
        self.assertIn('email already exists!', form.errors['email'])

    def test_invalid_email_format(self):
        form = UserEditForm(data=self.data(self.ali, email='not-an-email'), instance=self.ali)
        self.assertFalse(form.is_valid())
        self.assertIn('email', form.errors)


class TicketFormTests(TestCase):
    def data(self, **extra):
        data = {'message': 'سلام', 'name': 'رضا', 'email': 'r@example.com',
                'phone': '09120000000', 'subject': 'پیشنهاد'}
        data.update(extra)
        return data

    def test_valid(self):
        self.assertTrue(TicketForm(data=self.data()).is_valid())

    def test_phone_must_be_numeric(self):
        form = TicketForm(data=self.data(phone='0912abc'))
        self.assertFalse(form.is_valid())
        self.assertIn('شماره تلفن عددی نیست!', form.errors['phone'])

    def test_phone_max_length(self):
        self.assertFalse(TicketForm(data=self.data(phone='1' * 12)).is_valid())

    def test_invalid_email(self):
        self.assertFalse(TicketForm(data=self.data(email='bad')).is_valid())

    def test_subject_must_be_one_of_choices(self):
        self.assertFalse(TicketForm(data=self.data(subject='چیز دیگر')).is_valid())

    def test_all_fields_required(self):
        form = TicketForm(data={})
        self.assertFalse(form.is_valid())
        self.assertEqual(set(form.errors), {'message', 'name', 'email', 'phone', 'subject'})


class PostAndCommentAndSearchFormTests(TestCase):
    def test_create_post_form_valid(self):
        form = CreatePostForm(data={'description': 'متن', 'tags': 'django,python'})
        self.assertTrue(form.is_valid(), form.errors)

    def test_create_post_form_requires_description(self):
        form = CreatePostForm(data={'description': '', 'tags': 'django'})
        self.assertFalse(form.is_valid())
        self.assertIn('description', form.errors)

    def test_images_are_optional(self):
        form = CreatePostForm()
        self.assertFalse(form.fields['image1'].required)
        self.assertFalse(form.fields['image2'].required)

    def test_comment_form_requires_body(self):
        self.assertFalse(CommentForm(data={'body': ''}).is_valid())
        self.assertTrue(CommentForm(data={'body': 'سلام'}).is_valid())

    def test_search_form(self):
        self.assertFalse(SearchForm(data={'query': ''}).is_valid())
        self.assertTrue(SearchForm(data={'query': 'django'}).is_valid())


# ---------------------------------------------------------------- authentication

class PhoneAuthBackendTests(TestCase):
    def setUp(self):
        self.user = make_user('ali', phone='09121111111')
        self.backend = PhoneAuthBackend()

    def test_login_with_phone(self):
        self.assertEqual(self.backend.authenticate(None, username='09121111111', password=PASSWORD), self.user)

    def test_wrong_password(self):
        self.assertIsNone(self.backend.authenticate(None, username='09121111111', password='nope'))

    def test_unknown_phone(self):
        self.assertIsNone(self.backend.authenticate(None, username='09129999999', password=PASSWORD))

    def test_duplicate_phone_is_rejected(self):
        make_user('other', phone='09121111111')
        self.assertIsNone(self.backend.authenticate(None, username='09121111111', password=PASSWORD))

    def test_get_user(self):
        self.assertEqual(self.backend.get_user(self.user.pk), self.user)
        self.assertIsNone(self.backend.get_user(999999))

    def test_django_authenticate_accepts_phone_and_username(self):
        self.assertEqual(authenticate(username='09121111111', password=PASSWORD), self.user)
        self.assertEqual(authenticate(username='ali', password=PASSWORD), self.user)
        self.assertIsNone(authenticate(username='ali', password='wrong'))


class LoginLogoutViewTests(TestCase):
    def setUp(self):
        self.user = make_user('ali', phone='09121111111')

    def test_login_page(self):
        response = self.client.get(reverse('social:login'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'registration/login.html')

    def test_login_with_username(self):
        response = self.client.post(reverse('social:login'), {'username': 'ali', 'password': PASSWORD})
        self.assertRedirects(response, '/', fetch_redirect_response=False)
        self.assertEqual(int(self.client.session['_auth_user_id']), self.user.pk)

    def test_login_with_phone(self):
        response = self.client.post(reverse('social:login'), {'username': '09121111111', 'password': PASSWORD})
        self.assertRedirects(response, '/', fetch_redirect_response=False)
        self.assertEqual(int(self.client.session['_auth_user_id']), self.user.pk)

    def test_wrong_password_does_not_login(self):
        response = self.client.post(reverse('social:login'), {'username': 'ali', 'password': 'wrong'})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_inactive_user_cannot_login(self):
        self.user.is_active = False
        self.user.save()
        response = self.client.post(reverse('social:login'), {'username': 'ali', 'password': PASSWORD})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_logout_redirects_to_login_and_clears_session(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('social:logout'))
        self.assertRedirects(response, reverse('social:login'), fetch_redirect_response=False)
        self.assertNotIn('_auth_user_id', self.client.session)


# ---------------------------------------------------------------- register / edit user

class RegisterViewTests(TestCase):
    def data(self, **extra):
        data = {'username': 'newuser', 'first_name': 'نو', 'last_name': 'کاربر',
                'phone': '09123456789', 'password': PASSWORD, 'password2': PASSWORD}
        data.update(extra)
        return data

    def test_get(self):
        response = self.client.get(reverse('social:register'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'registration/register.html')

    def test_valid_registration(self):
        response = self.client.post(reverse('social:register'), self.data())
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'registration/register_done.html')
        user = User.objects.get(username='newuser')
        self.assertTrue(user.check_password(PASSWORD))
        self.assertNotEqual(user.password, PASSWORD)
        self.assertEqual(user.phone, '09123456789')

    def test_password_mismatch_creates_no_user(self):
        response = self.client.post(reverse('social:register'), self.data(password2='other-pass-1'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'registration/register.html')
        self.assertFalse(User.objects.filter(username='newuser').exists())

    def test_duplicate_phone_creates_no_user(self):
        make_user('ali', phone='09123456789')
        self.client.post(reverse('social:register'), self.data())
        self.assertFalse(User.objects.filter(username='newuser').exists())

    @unittest.expectedFailure
    def test_register_without_phone_when_another_user_has_no_phone(self):
        # باگ شناخته‌شده: clean_phone برای phone=None هم دنبال کاربر با phone خالی می‌گرده
        # و دومین کاربرِ بدون شماره رد می‌شه. وقتی درست بشه این تست "unexpected success" می‌ده؛
        # اون موقع @unittest.expectedFailure رو بردار.
        User.objects.create_user(username='nophone', password=PASSWORD)
        self.client.post(reverse('social:register'), self.data(phone=''))
        self.assertTrue(User.objects.filter(username='newuser').exists())


class EditUserViewTests(TestCase):
    def setUp(self):
        self.user = make_user('ali')
        self.other = make_user('sara')
        self.url = reverse('social:edit_user')

    def data(self, **extra):
        data = {'username': 'ali', 'first_name': 'علی', 'last_name': 'رضایی',
                'email': self.user.email, 'phone': self.user.phone, 'job': 'برنامه‌نویس'}
        data.update(extra)
        return data

    def test_login_required(self):
        response = self.client.get(self.url)
        self.assertRedirects(response, login_redirect(self.url), fetch_redirect_response=False)

    def test_get_shows_current_data(self):
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['user_form'].instance, self.user)

    def test_valid_post_updates_user(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url, self.data())
        self.assertRedirects(response, reverse('social:profile'), fetch_redirect_response=False)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, 'علی')
        self.assertEqual(self.user.job, 'برنامه‌نویس')

    def test_duplicate_phone_is_rejected(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url, self.data(phone=self.other.phone))
        self.assertEqual(response.status_code, 200)
        self.assertIn('phone', response.context['user_form'].errors)
        self.user.refresh_from_db()
        self.assertNotEqual(self.user.phone, self.other.phone)

    def test_user_edits_only_own_account(self):
        self.client.force_login(self.user)
        self.client.post(self.url, self.data(first_name='تغییر'))
        self.other.refresh_from_db()
        self.assertNotEqual(self.other.first_name, 'تغییر')

    @unittest.expectedFailure
    def test_edit_with_blank_email_when_another_user_has_blank_email(self):
        # باگ شناخته‌شده: clean_email برای email خالی هم "already exists" می‌ده
        # (همه‌ی کاربرهای جدید email='' دارند). وقتی درست بشه expectedFailure رو بردار.
        a = User.objects.create_user(username='a', password=PASSWORD)
        User.objects.create_user(username='b', password=PASSWORD)
        self.client.force_login(a)
        response = self.client.post(self.url, {'username': 'a', 'first_name': 'x', 'last_name': 'y',
                                               'email': '', 'phone': ''})
        self.assertEqual(response.status_code, 302)


# ---------------------------------------------------------------- profile / users

class ProfileViewTests(TestCase):
    def setUp(self):
        self.user = make_user('ali')
        self.url = reverse('social:profile')

    def test_anonymous_is_redirected_to_login(self):
        self.assertRedirects(self.client.get(self.url), reverse('social:login'), fetch_redirect_response=False)
        self.assertRedirects(self.client.get('/'), reverse('social:login'), fetch_redirect_response=False)

    def test_context(self):
        sara = make_user('sara')
        mine = make_post(self.user, 'پست من')
        saved = make_post(sara, 'پست ذخیره‌شده')
        saved.saved_by.add(self.user)
        Contact.objects.create(user_from=self.user, user_to=sara)
        Contact.objects.create(user_from=sara, user_to=self.user)

        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'social/profile.html')
        self.assertEqual(list(response.context['my_posts']), [mine])
        self.assertEqual(list(response.context['saved_posts']), [saved])
        self.assertEqual(response.context['following'], [sara])
        self.assertEqual(response.context['followers'], [sara])

    def test_my_posts_limited_to_eight(self):
        for i in range(9):
            make_post(self.user, f'پست {i}')
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertEqual(len(response.context['my_posts']), 8)


class UserListAndDetailViewTests(TestCase):
    def setUp(self):
        self.ali = make_user('ali')
        self.sara = make_user('sara')

    def test_user_list_requires_login(self):
        url = reverse('social:user_list')
        self.assertRedirects(self.client.get(url), login_redirect(url), fetch_redirect_response=False)

    def test_user_list_shows_only_active_users(self):
        gone = make_user('gone')
        gone.is_active = False
        gone.save()
        self.client.force_login(self.ali)
        response = self.client.get(reverse('social:user_list'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'user/user_list.html')
        self.assertIn(self.sara, response.context['users'])
        self.assertNotIn(gone, response.context['users'])

    def test_user_detail(self):
        self.client.force_login(self.ali)
        response = self.client.get(reverse('social:user_detail', args=['sara']))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'user/user_detail.html')
        self.assertEqual(response.context['user'], self.sara)

    def test_user_detail_requires_login(self):
        url = reverse('social:user_detail', args=['sara'])
        self.assertRedirects(self.client.get(url), login_redirect(url), fetch_redirect_response=False)

    def test_user_detail_unknown_or_inactive_is_404(self):
        self.sara.is_active = False
        self.sara.save()
        self.client.force_login(self.ali)
        self.assertEqual(self.client.get(reverse('social:user_detail', args=['sara'])).status_code, 404)
        self.assertEqual(self.client.get(reverse('social:user_detail', args=['nobody'])).status_code, 404)

    def test_contact_pages(self):
        self.client.force_login(self.ali)
        for rel in ('following', 'followers'):
            with self.subTest(rel=rel):
                response = self.client.get(reverse('social:user_contact', args=['sara', rel]))
                self.assertEqual(response.status_code, 200)

    def test_user_profile_by_id_shows_only_that_users_posts(self):
        mine = make_post(self.ali, 'پست علی')
        make_post(self.sara, 'پست سارا')
        response = self.client.get(reverse('social:user_profile', args=[self.ali.id]))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'social/user_profile.html')
        self.assertEqual(list(response.context['posts']), [mine])

    def test_user_profile_unknown_is_404(self):
        self.assertEqual(self.client.get(reverse('social:user_profile', args=[99999])).status_code, 404)


# ---------------------------------------------------------------- posts

class PostListViewTests(TestCase):
    def setUp(self):
        self.user = make_user('ali')
        self.url = reverse('social:post_list')

    def test_anonymous_can_see_feed(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'social/list.html')

    def test_pagination_and_ordering_by_likes(self):
        posts = [make_post(self.user, f'پست {i}', total_likes=10 - i) for i in range(4)]
        page1 = self.client.get(self.url).context['posts']
        page2 = self.client.get(self.url, {'page': 2}).context['posts']
        self.assertEqual(list(page1), posts[:3])
        self.assertEqual(list(page2), posts[3:])

    def test_invalid_page_falls_back_to_first(self):
        make_post(self.user)
        response = self.client.get(self.url, {'page': 'abc'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['posts'].number, 1)

    def test_page_out_of_range_gives_empty_list(self):
        make_post(self.user)
        response = self.client.get(self.url, {'page': 99})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['posts']), [])

    def test_latest_users_limited_to_four(self):
        for i in range(6):
            make_user(f'user{i}')
        response = self.client.get(self.url)
        self.assertEqual(len(response.context['latest_users']), 4)

    def test_filter_by_tag(self):
        tagged = make_post(self.user, 'برچسب‌دار', tags=['django'])
        make_post(self.user, 'بدون برچسب')
        response = self.client.get(reverse('social:post_list_by_tag', args=['django']))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['posts']), [tagged])
        self.assertEqual(response.context['tag'].slug, 'django')

    def test_unknown_tag_is_404(self):
        response = self.client.get(reverse('social:post_list_by_tag', args=['nothing']))
        self.assertEqual(response.status_code, 404)

    def test_ajax_request_returns_partial_template(self):
        make_post(self.user)
        response = self.client.get(self.url, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'social/list_ajax.html')
        self.assertTemplateNotUsed(response, 'social/list.html')


class PostDetailViewTests(TestCase):
    def setUp(self):
        self.user = make_user('ali')
        self.post = make_post(self.user, tags=['a', 'b'])

    def url(self, pk=None):
        return reverse('social:post_detail', args=[pk or self.post.pk])

    def test_detail(self):
        response = self.client.get(self.url())
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'social/detail.html')
        self.assertEqual(response.context['post'], self.post)

    def test_unknown_post_is_404(self):
        self.assertEqual(self.client.get(self.url(99999)).status_code, 404)

    def test_only_active_comments_are_shown(self):
        shown = Comment.objects.create(post=self.post, name='x', body='تایید شده', active=True)
        Comment.objects.create(post=self.post, name='y', body='تایید نشده', active=False)
        response = self.client.get(self.url())
        self.assertEqual(list(response.context['comments']), [shown])

    def test_similar_posts_share_tags_and_are_sorted_by_shared_count(self):
        two_shared = make_post(self.user, 'دو برچسب مشترک', tags=['a', 'b'])
        one_shared = make_post(self.user, 'یک برچسب مشترک', tags=['a'])
        make_post(self.user, 'بی‌ربط', tags=['c'])
        response = self.client.get(self.url())
        self.assertEqual(list(response.context['similar_posts']), [two_shared, one_shared])

    def test_similar_posts_exclude_itself_and_are_limited_to_two(self):
        for i in range(3):
            make_post(self.user, f'مشابه {i}', tags=['a'])
        similar = list(self.client.get(self.url()).context['similar_posts'])
        self.assertEqual(len(similar), 2)
        self.assertNotIn(self.post, similar)


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class CreatePostViewTests(TestCase):
    def setUp(self):
        self.user = make_user('ali')
        self.url = reverse('social:create_post')

    def test_login_required(self):
        self.assertRedirects(self.client.get(self.url), login_redirect(self.url), fetch_redirect_response=False)

    def test_get(self):
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'forms/create_post.html')

    def test_create_post_with_two_images_and_tags(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url, {
            'description': 'پست جدید', 'tags': 'django,python',
            'image1': make_image_file('a.png'), 'image2': make_image_file('b.png'),
        })
        self.assertRedirects(response, reverse('social:profile'), fetch_redirect_response=False)
        post = Post.objects.get()
        self.assertEqual(post.author, self.user)
        self.assertEqual(post.description, 'پست جدید')
        self.assertEqual(set(post.tags.names()), {'django', 'python'})
        self.assertEqual(post.images.count(), 2)

    def test_invalid_form_creates_nothing(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url, {'description': '', 'tags': 'x'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Post.objects.count(), 0)


class EditAndDeletePostViewTests(TestCase):
    def setUp(self):
        self.owner = make_user('ali')
        self.stranger = make_user('sara')
        self.post = make_post(self.owner, 'متن قدیمی', tags=['x'])
        self.edit_url = reverse('social:edit_post', args=[self.post.pk])
        self.delete_url = reverse('social:delete_post', args=[self.post.pk])

    def test_login_required(self):
        self.assertRedirects(self.client.get(self.edit_url), login_redirect(self.edit_url),
                             fetch_redirect_response=False)
        self.assertRedirects(self.client.get(self.delete_url), login_redirect(self.delete_url),
                             fetch_redirect_response=False)

    def test_owner_can_open_and_edit(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(self.edit_url).status_code, 200)
        response = self.client.post(self.edit_url, {'description': 'متن جدید', 'tags': 'y'})
        self.assertRedirects(response, reverse('social:profile'), fetch_redirect_response=False)
        self.post.refresh_from_db()
        self.assertEqual(self.post.description, 'متن جدید')

    def test_stranger_cannot_edit(self):
        self.client.force_login(self.stranger)
        self.assertEqual(self.client.get(self.edit_url).status_code, 404)
        self.assertEqual(self.client.post(self.edit_url, {'description': 'هک', 'tags': 'y'}).status_code, 404)
        self.post.refresh_from_db()
        self.assertEqual(self.post.description, 'متن قدیمی')

    def test_owner_delete_flow(self):
        self.client.force_login(self.owner)
        response = self.client.get(self.delete_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'forms/delete_post.html')
        self.assertTrue(Post.objects.filter(pk=self.post.pk).exists())  # GET چیزی پاک نمی‌کنه
        response = self.client.post(self.delete_url)
        self.assertRedirects(response, reverse('social:profile'), fetch_redirect_response=False)
        self.assertFalse(Post.objects.filter(pk=self.post.pk).exists())

    def test_stranger_cannot_delete(self):
        self.client.force_login(self.stranger)
        self.assertEqual(self.client.get(self.delete_url).status_code, 404)
        self.assertEqual(self.client.post(self.delete_url).status_code, 404)
        self.assertTrue(Post.objects.filter(pk=self.post.pk).exists())


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class DeleteImageViewTests(TestCase):
    def setUp(self):
        self.user = make_user('ali')
        self.post = make_post(self.user)
        self.image = Image.objects.create(post=self.post, image_file=make_image_file())
        self.url = reverse('social:delete_image', args=[self.image.pk])

    def test_login_required(self):
        self.assertRedirects(self.client.get(self.url), login_redirect(self.url), fetch_redirect_response=False)
        self.assertTrue(Image.objects.filter(pk=self.image.pk).exists())

    def test_logged_in_user_deletes_image_and_file(self):
        path = self.image.image_file.path
        storage = self.image.image_file.storage
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertRedirects(response, reverse('social:profile'), fetch_redirect_response=False)
        self.assertFalse(Image.objects.filter(pk=self.image.pk).exists())
        self.assertFalse(storage.exists(path))

    def test_unknown_image_is_404(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse('social:delete_image', args=[99999])).status_code, 404)


# ---------------------------------------------------------------- search (needs pg_trgm)

class PostSearchViewTests(TestCase):
    @classmethod
    def setUpClass(cls):
        # دیتابیس تستِ جنگو از template1 ساخته می‌شه و pg_trgm توش نیست
        with connection.cursor() as cursor:
            cursor.execute('CREATE EXTENSION IF NOT EXISTS pg_trgm')
        super().setUpClass()

    def setUp(self):
        self.user = make_user('ali')
        self.url = reverse('social:post_search')

    def test_without_query_shows_nothing(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'social/search.html')
        self.assertIsNone(response.context['query'])
        self.assertEqual(list(response.context['results']), [])

    def test_empty_query_is_invalid(self):
        response = self.client.get(self.url, {'query': ''})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['results']), [])

    def test_finds_by_description(self):
        match = make_post(self.user, 'learning django is fun')
        make_post(self.user, 'something completely different')
        response = self.client.get(self.url, {'query': 'django'})
        self.assertIn(match, list(response.context['results']))
        self.assertEqual(response.context['query'], 'django')

    def test_finds_persian_description_by_substring(self):
        match = make_post(self.user, 'آموزش جنگو برای مبتدی‌ها')
        response = self.client.get(self.url, {'query': 'جنگو'})
        self.assertIn(match, list(response.context['results']))

    def test_finds_by_tag(self):
        match = make_post(self.user, 'unrelated text', tags=['python'])
        response = self.client.get(self.url, {'query': 'python'})
        self.assertIn(match, list(response.context['results']))

    def test_no_match(self):
        make_post(self.user, 'hello world')
        response = self.client.get(self.url, {'query': 'zzzqqqxxx'})
        self.assertEqual(list(response.context['results']), [])


# ---------------------------------------------------------------- comments

class PostCommentViewTests(TestCase):
    def setUp(self):
        self.post = make_post(make_user('ali'))
        self.url = reverse('social:post_comment', args=[self.post.pk])

    def test_get_not_allowed(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_valid_comment_is_saved_inactive(self):
        response = self.client.post(self.url, {'body': 'سلام'})
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'forms/comment.html')
        comment = Comment.objects.get()
        self.assertEqual(comment.body, 'سلام')
        self.assertEqual(comment.post, self.post)
        self.assertFalse(comment.active)
        self.assertEqual(response.context['comment'], comment)

    def test_empty_comment_is_not_saved(self):
        response = self.client.post(self.url, {'body': ''})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Comment.objects.count(), 0)
        self.assertIsNone(response.context['comment'])

    def test_unknown_post_is_404(self):
        url = reverse('social:post_comment', args=[99999])
        self.assertEqual(self.client.post(url, {'body': 'x'}).status_code, 404)


# ---------------------------------------------------------------- like / save / follow (AJAX)

class LikePostViewTests(TestCase):
    def setUp(self):
        self.user = make_user('ali')
        self.post = make_post(make_user('sara'))
        self.url = reverse('social:like_post')

    def test_anonymous_redirected(self):
        response = self.client.post(self.url, {'post_id': self.post.pk})
        self.assertRedirects(response, login_redirect(self.url), fetch_redirect_response=False)
        self.assertEqual(self.post.likes.count(), 0)

    def test_get_not_allowed(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_like_then_unlike(self):
        self.client.force_login(self.user)
        first = self.client.post(self.url, {'post_id': self.post.pk}).json()
        self.assertEqual(first, {'liked': True, 'likes_count': 1})
        self.assertIn(self.user, self.post.likes.all())
        second = self.client.post(self.url, {'post_id': self.post.pk}).json()
        self.assertEqual(second, {'liked': False, 'likes_count': 0})
        self.assertEqual(self.post.likes.count(), 0)

    def test_missing_post_id(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.post(self.url, {}).json(), {'error': 'Invalid post id'})

    def test_unknown_post(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.post(self.url, {'post_id': 99999}).status_code, 404)


class SavePostViewTests(TestCase):
    def setUp(self):
        self.user = make_user('ali')
        self.post = make_post(make_user('sara'))
        self.url = reverse('social:save_post')

    def test_anonymous_redirected(self):
        response = self.client.post(self.url, {'post_id': self.post.pk})
        self.assertRedirects(response, login_redirect(self.url), fetch_redirect_response=False)

    def test_get_not_allowed(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_save_then_unsave(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.post(self.url, {'post_id': self.post.pk}).json(), {'saved': True})
        self.assertIn(self.post, self.user.saved_posts.all())
        self.assertEqual(self.client.post(self.url, {'post_id': self.post.pk}).json(), {'saved': False})
        self.assertEqual(self.user.saved_posts.count(), 0)

    def test_missing_post_id(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.post(self.url, {}).json(), {'error': 'Invalid request'})


class UserFollowViewTests(TestCase):
    def setUp(self):
        self.ali = make_user('ali')
        self.sara = make_user('sara')
        self.url = reverse('social:user_follow')

    def test_anonymous_redirected(self):
        response = self.client.post(self.url, {'id': self.sara.pk})
        self.assertRedirects(response, login_redirect(self.url), fetch_redirect_response=False)

    def test_get_not_allowed(self):
        self.client.force_login(self.ali)
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_follow_then_unfollow(self):
        self.client.force_login(self.ali)
        data = self.client.post(self.url, {'id': self.sara.pk}).json()
        self.assertEqual(data, {'follow': True, 'following': 0, 'followers': 1})
        self.assertTrue(Contact.objects.filter(user_from=self.ali, user_to=self.sara).exists())

        data = self.client.post(self.url, {'id': self.sara.pk}).json()
        self.assertEqual(data, {'follow': False, 'following': 0, 'followers': 0})
        self.assertFalse(Contact.objects.filter(user_from=self.ali, user_to=self.sara).exists())

    def test_cannot_follow_yourself(self):
        self.client.force_login(self.ali)
        response = self.client.post(self.url, {'id': self.ali.pk})
        self.assertEqual(response.status_code, 400)
        self.assertIn('error', response.json())
        self.assertEqual(Contact.objects.count(), 0)

    def test_unknown_user(self):
        self.client.force_login(self.ali)
        self.assertEqual(self.client.post(self.url, {'id': 99999}).json(), {'error': 'User not found'})

    def test_missing_id(self):
        self.client.force_login(self.ali)
        self.assertEqual(self.client.post(self.url, {}).json(), {'error': 'Invalid request'})

    def test_follow_is_one_directional(self):
        self.client.force_login(self.ali)
        self.client.post(self.url, {'id': self.sara.pk})
        self.assertFalse(self.sara.following.filter(pk=self.ali.pk).exists())


# ---------------------------------------------------------------- ticket view

class TicketViewTests(TestCase):
    def setUp(self):
        self.url = reverse('social:ticket')
        self.data = {'message': 'سلام', 'name': 'رضا', 'email': 'r@example.com',
                     'phone': '09120000000', 'subject': 'پیشنهاد'}

    def test_get(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'forms/ticket.html')

    def test_valid_ticket_is_saved_and_emailed(self):
        response = self.client.post(self.url, self.data)
        self.assertEqual(response.status_code, 200)
        ticket = Ticket.objects.get()
        self.assertEqual(ticket.name, 'رضا')
        self.assertEqual(ticket.subject, 'پیشنهاد')
        self.assertEqual(ticket.status, Ticket.Status.NEW)
        self.assertIsNone(ticket.user)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, 'پیشنهاد')
        self.assertIn('سلام', mail.outbox[0].body)

    def test_ticket_is_linked_to_logged_in_user(self):
        user = make_user('ali')
        self.client.force_login(user)
        self.client.post(self.url, self.data)
        self.assertEqual(Ticket.objects.get().user, user)

    def test_ticket_is_saved_even_if_email_fails(self):
        with patch('social.views.send_mail', side_effect=Exception('smtp down')):
            response = self.client.post(self.url, self.data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Ticket.objects.count(), 1)

    def test_invalid_ticket_is_not_saved(self):
        self.data['phone'] = 'abc'
        response = self.client.post(self.url, self.data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Ticket.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)
        self.assertIn('phone', response.context['forms'].errors)


# ---------------------------------------------------------------- template tags

class TemplateTagTests(TestCase):
    def test_fa_num(self):
        self.assertEqual(extras.fa_num('0123456789'), '۰۱۲۳۴۵۶۷۸۹')
        self.assertEqual(extras.fa_num(120), '۱۲۰')
        self.assertEqual(extras.fa_num(None), '')
        self.assertEqual(extras.fa_num('abc'), 'abc')

    def test_fa_num_in_template(self):
        html = Template('{% load social_extras %}{{ n|fa_num }}').render(Context({'n': 42}))
        self.assertEqual(html, '۴۲')

    def test_with_files_skips_empty_images(self):
        with_file = Image(image_file='post_images/a.png')
        empty = Image()
        self.assertEqual(extras.with_files([empty, with_file]), [with_file])

    def test_is_liked_by(self):
        ali, sara = make_user('ali'), make_user('sara')
        post = make_post(sara)
        self.assertFalse(extras.is_liked_by(post, ali))
        post.likes.add(ali)
        self.assertTrue(extras.is_liked_by(post, ali))
        self.assertFalse(extras.is_liked_by(post, AnonymousUser()))

    def test_is_saved_by(self):
        ali, sara = make_user('ali'), make_user('sara')
        post = make_post(sara)
        self.assertFalse(extras.is_saved_by(post, ali))
        post.saved_by.add(ali)
        self.assertTrue(extras.is_saved_by(post, ali))
        self.assertFalse(extras.is_saved_by(post, AnonymousUser()))

    def test_is_followed_by(self):
        ali, sara = make_user('ali'), make_user('sara')
        self.assertFalse(extras.is_followed_by(sara, ali))
        Contact.objects.create(user_from=ali, user_to=sara)
        self.assertTrue(extras.is_followed_by(sara, ali))
        self.assertFalse(extras.is_followed_by(ali, sara))
        self.assertFalse(extras.is_followed_by(sara, AnonymousUser()))

    def test_bs_field_text_input(self):
        html = extras.bs_field(SearchForm()['query'])
        self.assertIn('form-control', html)

    def test_bs_field_extra_class(self):
        html = extras.bs_field(SearchForm()['query'], 'rounded-pill')
        self.assertIn('form-control', html)
        self.assertIn('rounded-pill', html)

    def test_bs_field_marks_invalid(self):
        form = SearchForm(data={})
        form.is_valid()
        self.assertIn('is-invalid', extras.bs_field(form['query']))

    def test_bs_field_valid_has_no_invalid_class(self):
        form = SearchForm(data={'query': 'x'})
        form.is_valid()
        self.assertNotIn('is-invalid', extras.bs_field(form['query']))

    def test_bs_field_select_and_textarea(self):
        form = TicketForm()
        self.assertIn('form-select', extras.bs_field(form['subject']))
        self.assertIn('rows="4"', extras.bs_field(form['message']))

    def test_bs_field_removes_input_sm(self):
        html = extras.bs_field(CommentForm()['body'])
        self.assertNotIn('input-sm', html)
        self.assertIn('form-control', html)

    def test_bs_field_checkbox(self):
        class Agree(forms.Form):
            agree = forms.BooleanField()

        self.assertIn('form-check-input', extras.bs_field(Agree()['agree']))

    def test_bs_field_image_input_is_plain(self):
        html = extras.bs_field(CreatePostForm()['image1'])
        self.assertIn('accept="image/*"', html)
        self.assertNotIn('Currently', html)


# ---------------------------------------------------------------- admin

class AdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser(username='boss', password=PASSWORD, email='boss@example.com')
        cls.user = make_user('ali')
        cls.post = make_post(cls.user, tags=['x'])
        Comment.objects.create(post=cls.post, name='n', body='b')
        Contact.objects.create(user_from=cls.admin, user_to=cls.user)
        cls.ticket = Ticket.objects.create(name='رضا', email='r@example.com', phone='0912',
                                           subject='پیشنهاد', message='سلام')

    def setUp(self):
        self.client.force_login(self.admin)

    def test_all_changelists_load(self):
        for model in ('user', 'post', 'comment', 'image', 'contact', 'ticket'):
            with self.subTest(model=model):
                response = self.client.get(reverse(f'admin:social_{model}_changelist'))
                self.assertEqual(response.status_code, 200)

    def test_add_and_change_pages_load(self):
        self.assertEqual(self.client.get(reverse('admin:social_ticket_add')).status_code, 200)
        self.assertEqual(self.client.get(reverse('admin:social_ticket_change', args=[self.ticket.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse('admin:social_post_change', args=[self.post.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse('admin:social_user_change', args=[self.user.pk])).status_code, 200)

    def test_admin_index_is_persian(self):
        response = self.client.get(reverse('admin:index'))
        self.assertContains(response, 'تیکت')
        self.assertContains(response, 'پست')

    def test_non_staff_cannot_open_admin(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('admin:social_ticket_changelist'))
        self.assertEqual(response.status_code, 302)

    def test_ticket_search_and_filter(self):
        url = reverse('admin:social_ticket_changelist')
        self.assertEqual(self.client.get(url, {'q': 'رضا'}).status_code, 200)
        self.assertEqual(self.client.get(url, {'status__exact': 'new'}).status_code, 200)

    def test_ticket_actions(self):
        url = reverse('admin:social_ticket_changelist')
        self.client.post(url, {'action': 'mark_in_progress', '_selected_action': [self.ticket.pk], 'index': 0})
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, Ticket.Status.IN_PROGRESS)
        self.client.post(url, {'action': 'mark_closed', '_selected_action': [self.ticket.pk], 'index': 0})
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, Ticket.Status.CLOSED)

    def test_post_deactivation_action(self):
        url = reverse('admin:social_post_changelist')
        self.client.post(url, {'action': 'make_deactivation', '_selected_action': [self.post.pk], 'index': 0})
        self.post.refresh_from_db()
        self.assertFalse(self.post.active)
