from django.contrib import admin

from .models import Devoir, Question, Quiz, Remise, Reponse, ResultatQuiz

admin.site.register([Quiz, Question, Reponse, ResultatQuiz, Devoir, Remise])
