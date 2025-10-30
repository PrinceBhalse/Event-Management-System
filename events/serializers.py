from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import UserProfile, Event, RSVP, Review

User = get_user_model()

class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserProfile
        fields = ['full_name', 'bio', 'location', 'profile_picture']

class UserSerializer(serializers.ModelSerializer):
    profile = UserProfileSerializer(read_only=True)
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'profile']

class EventSerializer(serializers.ModelSerializer):
    organizer = UserSerializer(read_only=True)
    invited = serializers.PrimaryKeyRelatedField(many=True, read_only=True)

    class Meta:
        model = Event
        fields = ['id', 'title', 'description', 'organizer', 'location',
                  'start_time', 'end_time', 'is_public', 'invited', 'created_at', 'updated_at']
        read_only_fields = ['organizer', 'created_at', 'updated_at']

class EventCreateUpdateSerializer(serializers.ModelSerializer):
    invited = serializers.PrimaryKeyRelatedField(many=True, queryset=User.objects.all(), required=False)

    class Meta:
        model = Event
        fields = ['id', 'title', 'description', 'location',
                  'start_time', 'end_time', 'is_public', 'invited']

    def validate(self, data):
        s = data.get('start_time')
        e = data.get('end_time')
        if s and e and s >= e:
            raise serializers.ValidationError("start_time must be before end_time")
        return data

class RSVPSerializer(serializers.ModelSerializer):
    class Meta:
        model = RSVP
        fields = ['id', 'event', 'user', 'status']  # Removed created_at
        read_only_fields = ['user']

    def create(self, validated_data):
        user = self.context['request'].user
        validated_data['user'] = user
        return super().create(validated_data)




class ReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = Review
        fields = ['id', 'event', 'user', 'rating', 'comment']
        read_only_fields = ['user', 'event']

    def create(self, validated_data):
        validated_data['user'] = self.context['request'].user
        return super().create(validated_data)




